#!/usr/bin/env python3
"""Agent-41 independent audit of the Drunken Goddess Reflux PS4 v2.1 final
single-file .pkg (P93-25) plus the fix09 movie-layout / boot-logo parity checks.

Pure standard library. It never trusts pre-computed summaries: it re-hashes the
downloaded .pkg and every extracted payload, re-parses the ISO-BMFF boxes of the
original logo payloads (cut straight out of the original Windows .pak) and of
the packaged 720p logo payloads, re-parses the packaged asset manifest / bundle
reference / shader manifest / release metadata, and checks the declared ELF ->
fSELF chain and ELF token surface.

Run (paths default to this RDP's agent-41 work locations; override as needed):

  python tools/ps4/p93/agent41/audit_p93_final_pkg.py \
      --pkg D:/work/p93_agent41/final/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \
      --uroot D:/work/p93_agent41/final/extract/uroot \
      --entries D:/work/p93_agent41/entries \
      --elf C:/dgps4-a41/work/p93/declared/drunken_goddess.elf \
      --repro-dir D:/work/p93_agent41/repro

Exit code: 0 when all integrity checks pass (parity gaps are still reported in
the JSON under fix09_parity), 1 when an integrity check fails. With --strict,
also exit 1 when any fix09 parity contract check fails.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import math
import os
import re
import struct
import sys
from fractions import Fraction
from pathlib import Path

SCHEMA = "dgps4.p93.agent41.final-audit/1"

PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
PKG_BYTES = 2784952320
PKG_SHA256 = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
PKG_MD5 = "2ff15c6578807a96f54cb398f18ca41a"
PKG_MAGIC = "7f434e54"

ELF_BYTES = 8561560
ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
EBOOT_BYTES = 6904240
EBOOT_SHA256 = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
OELF_BYTES = 8797320
OELF_SHA256 = "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3"
ALT_REPRO_OELF_SHA256 = "91bd315688f941675400f68864b6f9a0ace30eebb44503da6028b285d3287c18"
ALT_REPRO_EBOOT_SHA256 = "65fd2dffe73172d40e8508f06f810ea86f8fc01729a1e79998ab32c0856037be"
EBOOT_EMBEDDED_PATH = "C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf"
EBOOT_EMBEDDED_PATH_OFFSET = 0x65C1A9

BUNDLE_MANIFEST_SHA256 = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
BUNDLE_MANIFEST_BYTES = 1131680
BUNDLE_REFERENCE_SHA256 = "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c"
BUNDLE_REFERENCE_LABEL = "bundle-uniform720-v2"
BUNDLE_PACK_BYTES = 2444803422
BUNDLE_LOOSE_BYTES = 118386369
BUNDLE_TOTAL_BYTES = 2563189791
BUNDLE_BUDGET_BYTES = 2684354560
BUNDLE_HEADROOM_BYTES = 121164769

# Build-time shader-manifest.json was CRLF (3059 B, 8cfd506e...) while the git
# copy in reports/evidence/p92 is LF-normalized (2954 B, 456d857f...).
SHADER_MANIFEST_DECLARED_SHA256 = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
SHADER_MANIFEST_DECLARED_BYTES = 3059
SHADER_MANIFEST_GIT_LF_BYTES = 2954
SHADER_MANIFEST_GIT_LF_SHA256 = "456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073"

PREPARED_MANIFEST_SHA256 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
PREPARED_MANIFEST_BYTES = 292017
STALE_MANIFEST_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"

BOOT_PINS = {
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

RELEASE_DECLARED = {
    "release-manifest.json": (789, "732400311ee014b32faa07e1c0f5b8e9f8665f1b0a27bd663e92b7624fd87cdf"),
    "package-report.json": (272190, "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"),
    "build-info.txt": (2776, "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc"),
    "reproduce.sh": (96268, "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c"),
    "SHA256SUMS.txt": (646, "ff70bcb4a9e05008a731c495dda0beeb688d80c46061f2c70627a821096d96b3"),
    "shader-manifest.json": (SHADER_MANIFEST_GIT_LF_BYTES, SHADER_MANIFEST_GIT_LF_SHA256),
    "bundle_reference.json": (1259, BUNDLE_REFERENCE_SHA256),
    "final_delivery.json": (2331, "4bdaa760aa33062f362061b4599c3cce8b50b00b70cb47b1ff0be5024092620a"),
}

ORIGINAL_EXE_BYTES = 151393064
ORIGINAL_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ORIGINAL_LOGO_SELECTOR_VA = 0x144E488C0
ORIGINAL_LOGO_SELECTOR_RVA = 0x4E488C0
ORIGINAL_LOGO_SELECTOR_FILE_OFF = 0x4E47EC0
ORIGINAL_LOGO_SELECTOR_LEN = 0x15B
ORIGINAL_LOGO_SELECTOR_LITERALS = {
    "ja": 0x14719CFD4,
    "zh-Hans": 0x14793AAC0,
    "zh-CN": 0x14793DB88,
    "zh-SG": 0x14793DB98,
    "empty": 0x146922A20,
}
LOGO_VARIANTS = ["T_PRERENDER_OP_EN", "T_PRERENDER_OP_JP", "T_PRERENDER_OP_SC"]
LANG_MATRIX = [
    "en", "ja", "JA", "ja-JP", "ja_JP", "japanese", "jaX", "jp",
    "zh-Hans", "zh-hans", "ZH-HANS", "zh-Hans-CN", "zh-hans-cn",
    "zh-CN", "zh-cn", "ZH-CN", "zh-SG", "zh-sg", "ZH-SG",
    "zh-Hant", "zh-Hant-TW", "zh", "ko", "fr", "de", "es-419", "pt-BR", "",
]


# ---------------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprint(path: Path) -> dict:
    return {"bytes": path.stat().st_size, "sha256": sha256_file(path)}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def count_bytes(haystack: bytes, needle: bytes) -> int:
    n = 0
    pos = 0
    while True:
        idx = haystack.find(needle, pos)
        if idx < 0:
            return n
        n += 1
        pos = idx + 1


class Audit:
    def __init__(self) -> None:
        self.checks = []
        self.sections = {}

    def check(self, group: str, name: str, ok: bool, detail="") -> bool:
        ok = bool(ok)
        if not isinstance(detail, str):
            detail = json.dumps(detail, sort_keys=True)
        rec = {"group": group, "name": name, "ok": ok, "detail": detail[:4000]}
        self.checks.append(rec)
        self.sections.setdefault(group, []).append(rec)
        return ok

    def integrity_failures(self):
        return [c for c in self.checks if c["group"] == "integrity" and not c["ok"]]

    def parity_failures(self):
        return [c for c in self.checks if c["group"] == "fix09_parity" and not c["ok"]]

    def summary(self) -> dict:
        groups = {}
        for g in self.sections:
            cs = self.sections[g]
            groups[g] = {"total": len(cs), "passed": sum(1 for c in cs if c["ok"]),
                         "failed": sum(1 for c in cs if not c["ok"])}
        return {
            "total": len(self.checks),
            "passed": sum(1 for c in self.checks if c["ok"]),
            "failed": sum(1 for c in self.checks if not c["ok"]),
            "groups": groups,
            "integrity_failures": [f"{c['group']}.{c['name']}: {c['detail']}" for c in self.integrity_failures()],
            "fix09_parity_failures": [f"{c['group']}.{c['name']}: {c['detail']}" for c in self.parity_failures()],
        }


# ---------------------------------------------------------------------------
# ISO-BMFF (MP4) box parser
# ---------------------------------------------------------------------------

def iter_boxes(data: bytes, start: int = 0, end: int | None = None):
    if end is None:
        end = len(data)
    off = start
    while off + 8 <= end:
        size, typ = struct.unpack_from(">I4s", data, off)
        hdr = 8
        if size == 1:
            if off + 16 > end:
                break
            size = struct.unpack_from(">Q", data, off + 8)[0]
            hdr = 16
        elif size == 0:
            size = end - off
        if size < hdr or off + size > end:
            break
        yield {"type": typ.decode("latin1"), "start": off, "size": size,
               "header": hdr, "body": off + hdr, "end": off + size}
        off += size


def box_child(data: bytes, box: dict, typ: str):
    for c in iter_boxes(data, box["body"], box["end"]):
        if c["type"] == typ:
            return c
    return None


def box_path(data: bytes, box: dict, path):
    cur = box
    for typ in path:
        cur = box_child(data, cur, typ)
        if cur is None:
            return None
    return cur


def parse_mvhd(data: bytes, box: dict) -> dict:
    ver = data[box["body"]]
    p = box["body"] + 4
    if ver == 1:
        timescale = struct.unpack_from(">I", data, p + 16)[0]
        duration = struct.unpack_from(">Q", data, p + 20)[0]
    else:
        timescale = struct.unpack_from(">I", data, p + 8)[0]
        duration = struct.unpack_from(">I", data, p + 12)[0]
    return {"version": ver, "timescale": timescale, "duration": duration,
            "seconds": (duration / timescale) if timescale else 0.0}


def parse_stts(data: bytes, box: dict):
    body = box["body"]
    count = struct.unpack_from(">I", data, body + 4)[0]
    samples = 0
    ticks = 0
    entries = []
    p = body + 8
    for _ in range(min(count, 100000)):
        sc, sd = struct.unpack_from(">II", data, p)
        samples += sc
        ticks += sc * sd
        entries.append([sc, sd])
        p += 8
    return {"entries": len(entries), "samples": samples, "ticks": ticks,
            "runs": entries[:4]}


def parse_stsz(data: bytes, box: dict):
    body = box["body"]
    sample_size, sample_count = struct.unpack_from(">II", data, body + 4)
    return {"sample_size": sample_size, "sample_count": sample_count}


def parse_mp4(data: bytes) -> dict:
    top = list(iter_boxes(data, 0, len(data)))
    top_recs = [{"type": b["type"], "size": b["size"]} for b in top]
    top_types = [b["type"] for b in top]
    out = {
        "bytes": len(data),
        "top_level_boxes": top_recs,
        "moov_before_mdat": (("moov" in top_types and "mdat" in top_types)
                             and top_types.index("moov") < top_types.index("mdat")),
        "has_uuid": "uuid" in top_types,
        "faststart": (("moov" in top_types and "mdat" in top_types)
                      and top_types.index("moov") < top_types.index("mdat")),
        "video": None,
        "audio": None,
        "movie": None,
    }
    ftyp = next((b for b in top if b["type"] == "ftyp"), None)
    if ftyp is not None:
        body = ftyp["body"]
        out["major_brand"] = data[body:body + 4].decode("latin1")
        out["minor_version"] = struct.unpack_from(">I", data, body + 4)[0]
        brands = []
        for p in range(body + 8, ftyp["end"] - 3, 4):
            brands.append(data[p:p + 4].decode("latin1"))
        out["compatible_brands"] = brands
    moov = next((b for b in top if b["type"] == "moov"), None)
    if moov is None:
        return out
    mvhd = box_child(data, moov, "mvhd")
    if mvhd is not None:
        out["movie"] = parse_mvhd(data, mvhd)
    for trak in iter_boxes(data, moov["body"], moov["end"]):
        if trak["type"] != "trak":
            continue
        mdia = box_child(data, trak, "mdia")
        if mdia is None:
            continue
        hdlr = box_child(data, mdia, "hdlr")
        if hdlr is None:
            continue
        handler = data[hdlr["body"] + 8:hdlr["body"] + 12].decode("latin1")
        mdhd = box_child(data, mdia, "mdhd")
        mdhd_info = parse_mvhd(data, mdhd) if mdhd is not None else None
        minf = box_child(data, mdia, "minf")
        stbl = box_child(data, minf, "stbl") if minf is not None else None
        if stbl is None:
            continue
        stsd = box_child(data, stbl, "stsd")
        stts = box_child(data, stbl, "stts")
        stsz = box_child(data, stbl, "stsz")
        ctts = box_child(data, stbl, "ctts")
        stts_info = parse_stts(data, stts) if stts is not None else None
        stsz_info = parse_stsz(data, stsz) if stsz is not None else None
        tkhd = box_child(data, trak, "tkhd")
        tk_dims = None
        if tkhd is not None and tkhd["end"] - tkhd["start"] >= 8:
            w, h = struct.unpack_from(">II", data, tkhd["end"] - 8)
            tk_dims = [w / 65536.0, h / 65536.0]
        if handler == "vide":
            info = {
                "handler": handler, "has_ctts": ctts is not None,
                "mdhd": mdhd_info, "stts": stts_info, "stsz": stsz_info,
                "tkhd_dims": tk_dims, "timescale": mdhd_info["timescale"] if mdhd_info else 0,
            }
            if stts_info and stts_info["samples"]:
                samples = stts_info["samples"]
                ts = info["timescale"] or 1
                ticks = stts_info["ticks"] or 1
                info["frames"] = samples
                info["duration_seconds"] = ticks / ts
                frac = Fraction(samples * ts, ticks).limit_denominator(1001)
                info["fps"] = f"{frac.numerator}/{frac.denominator}"
                if ctts is None:
                    info["frames_stsz"] = stsz_info["sample_count"] if stsz_info else None
                run_ok = all(t[1] > 0 for t in stts_info["runs"])
                info["constant_frame_delta"] = run_ok
            if stsd is not None:
                entries = list(iter_boxes(data, stsd["body"] + 8, stsd["end"]))
                if entries:
                    e = entries[0]
                    info["codec_tag"] = e["type"]
                    if e["type"] in ("avc1", "avc3"):
                        info["width"] = struct.unpack_from(">H", data, e["start"] + 32)[0]
                        info["height"] = struct.unpack_from(">H", data, e["start"] + 34)[0]
                        avcc = None
                        for c in iter_boxes(data, e["start"] + 86, e["end"]):
                            if c["type"] == "avcC":
                                avcc = c
                                break
                        if avcc is not None:
                            cfg = data[avcc["body"]:avcc["end"]]
                            if len(cfg) >= 4:
                                pidc, compat, lidc = cfg[1], cfg[2], cfg[3]
                                prof = {66: "Baseline", 77: "Main", 88: "Extended",
                                        100: "High", 110: "High 10",
                                        122: "High 4:2:2", 244: "High 4:4:4"}.get(pidc, str(pidc))
                                level = f"{lidc // 10}.{lidc % 10}"
                                info["avcC"] = {
                                    "configurationVersion": cfg[0],
                                    "profile_idc": pidc, "profile": prof,
                                    "compat": compat, "level_idc": lidc,
                                    "level": level, "profile_level": f"{prof}@L{level}",
                                    "raw_hex": cfg[:8].hex(),
                                }
            out["video"] = info
        elif handler == "soun":
            info = {
                "handler": handler, "has_ctts": ctts is not None,
                "mdhd": mdhd_info, "stts": stts_info, "timescale": mdhd_info["timescale"] if mdhd_info else 0,
            }
            if stts_info:
                info["packets"] = stts_info["samples"]
                ts = info["timescale"] or 1
                info["media_seconds"] = stts_info["ticks"] / ts
            if stsd is not None:
                entries = list(iter_boxes(data, stsd["body"] + 8, stsd["end"]))
                if entries:
                    e = entries[0]
                    info["codec_tag"] = e["type"]
                    if e["type"] == "mp4a":
                        info["channels"] = struct.unpack_from(">H", data, e["start"] + 24)[0]
                        sr_fixed = struct.unpack_from(">I", data, e["start"] + 32)[0]
                        info["sample_rate"] = sr_fixed >> 16
                        info["object_type"] = "aac"
            out["audio"] = info
    return out


def mp4_metadata_summary(parsed: dict) -> dict:
    v = parsed.get("video") or {}
    a = parsed.get("audio") or {}
    av = v.get("avcC") or {}
    return {
        "width": v.get("width"),
        "height": v.get("height"),
        "profile_level": av.get("profile_level"),
        "profile": av.get("profile"),
        "level": av.get("level"),
        "frames": v.get("frames"),
        "fps": v.get("fps"),
        "duration_seconds": round(v.get("duration_seconds", 0.0), 6),
        "has_ctts": v.get("has_ctts"),
        "faststart": parsed.get("faststart"),
        "audio_codec_tag": a.get("codec_tag"),
        "audio_channels": a.get("channels"),
        "audio_sample_rate": a.get("sample_rate"),
        "audio_packets": a.get("packets"),
        "movie_seconds": round((parsed.get("movie") or {}).get("seconds", 0.0), 6),
        "top_level_boxes": [b["type"] for b in parsed.get("top_level_boxes", [])],
    }


# ---------------------------------------------------------------------------
# PE helpers (original exe)
# ---------------------------------------------------------------------------

def parse_pe(path: Path):
    data = path.read_bytes()
    if data[:2] != b"MZ":
        raise ValueError("not MZ")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\x00\x00":
        raise ValueError("not PE")
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    base = struct.unpack_from("<Q", data, opt + 24)[0]
    so = opt + optsz
    secs = []
    for i in range(nsec):
        off = so + i * 40
        name = data[off:off + 8].rstrip(b"\x00").decode("latin1")
        vsz, va, rsz, ra = struct.unpack_from("<IIII", data, off + 8)
        secs.append({"name": name, "vaddr": va, "vsize": vsz, "raw_off": ra, "raw_size": rsz})
    return data, {"pe_offset": pe, "machine": struct.unpack_from("<H", data, pe + 4)[0],
                  "optional_magic": magic, "image_base": base, "sections": secs}


def pe_off(pe: dict, va: int):
    rva = va - pe["image_base"]
    for s in pe["sections"]:
        if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["raw_size"]):
            return s["raw_off"] + (rva - s["vaddr"])
    return None


def pe_wstr(data: bytes, pe: dict, va: int, nchars: int = 64) -> str:
    off = pe_off(pe, va)
    raw = data[off:off + nchars * 2]
    return raw.decode("utf-16le", "replace").split("\x00")[0]


# ---------------------------------------------------------------------------
# Language-rule evaluation
# ---------------------------------------------------------------------------

def original_logo_variant(code: str) -> str:
    """Rule decoded from the original exe GetLocalizedLogoMovie (0x144e488c0):
    StartsWith ci "ja" -> JP; StartsWith ci "zh-Hans" -> SC; wcsicmp "zh-CN"
    or "zh-SG" -> SC; else EN."""
    low = code.lower()
    if low.startswith("ja"):
        return "JP"
    if low.startswith("zh-hans"):
        return "SC"
    if low in ("zh-cn", "zh-sg"):
        return "SC"
    return "EN"


def port_logo_variant(code: str) -> str:
    """Shipped boot_sequence.cpp logo_variant_for_language: exact ci ja/zh-Hans."""
    low = code.lower()
    if low == "ja":
        return "JP"
    if low == "zh-hans":
        return "SC"
    return "EN"


# ---------------------------------------------------------------------------
# main audit
# ---------------------------------------------------------------------------

def main() -> int:
    here = Path(__file__).resolve()
    repo = here.parents[4]
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=repo)
    ap.add_argument("--pkg", type=Path, default=Path(r"D:/work/p93_agent41/final") / PKG_NAME)
    ap.add_argument("--uroot", type=Path, default=Path(r"D:/work/p93_agent41/final/extract/uroot"))
    ap.add_argument("--entries", type=Path, default=Path(r"D:/work/p93_agent41/entries"))
    ap.add_argument("--elf", type=Path, default=Path(r"C:/dgps4-a41/work/p93/declared/drunken_goddess.elf"))
    ap.add_argument("--repro-dir", type=Path, default=Path(r"D:/work/p93_agent41/repro"))
    ap.add_argument("--declared", type=Path, default=here.parents[4] / "reports/evidence/p93/agent41/declared")
    ap.add_argument("--download-audit", type=Path,
                    default=here.parents[4] / "reports/evidence/p93/agent41/agent41_delivery_download.json")
    ap.add_argument("--original-exe", type=Path,
                    default=Path(r"C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"))
    ap.add_argument("--original-pak", type=Path,
                    default=Path(r"C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"))
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--strict", action="store_true",
                    help="exit non-zero when fix09 parity checks fail")
    args = ap.parse_args()

    out_path = args.out or (args.repo / "reports/evidence/p93/agent41/agent41_p93_final_audit.json")
    a = Audit()
    observed = {}

    def fp(p: Path):
        if not p.is_file():
            return {"exists": False, "path": str(p)}
        info = fingerprint(p)
        info.update({"exists": True, "path": str(p)})
        return info

    # =====================================================================
    # 1. delivery / package bytes / release metadata
    # =====================================================================
    g = "integrity"
    pkg = args.pkg
    h256 = hashlib.sha256()
    hmd5 = hashlib.md5()
    with open(pkg, "rb") as f:
        for chunk in iter(lambda: f.read(4 << 20), b""):
            h256.update(chunk)
            hmd5.update(chunk)
    pkg_size = pkg.stat().st_size
    pkg_sha = h256.hexdigest()
    pkg_md5 = hmd5.hexdigest()
    with open(pkg, "rb") as f:
        magic = f.read(4).hex()
    observed["package"] = {"name": pkg.name, "bytes": pkg_size, "sha256": pkg_sha,
                           "md5": pkg_md5, "magic": magic}
    a.check(g, "pkg_filename", pkg.name == PKG_NAME, pkg.name)
    a.check(g, "pkg_bytes", pkg_size == PKG_BYTES, f"{pkg_size} == {PKG_BYTES}")
    a.check(g, "pkg_sha256", pkg_sha == PKG_SHA256, pkg_sha)
    a.check(g, "pkg_md5", pkg_md5 == PKG_MD5, pkg_md5)
    a.check(g, "pkg_magic", magic == PKG_MAGIC, magic)

    dl = read_json(args.download_audit)
    a.check(g, "download_audit_verdict", dl.get("verdict") == "DELIVERY_DOWNLOAD_PASS",
            str(dl.get("verdict")))
    a.check(g, "download_audit_checks", dl.get("summary") == {"total": 73, "passed": 73, "failed": 0},
            str(dl.get("summary")))
    obs_dl = dl.get("observed", {})
    a.check(g, "download_audit_observed_match",
            obs_dl.get("sha256") == PKG_SHA256 and obs_dl.get("bytes") == PKG_BYTES
            and obs_dl.get("md5") == PKG_MD5 and obs_dl.get("magic") == PKG_MAGIC,
            f"sha={obs_dl.get('sha256')} bytes={obs_dl.get('bytes')} md5={obs_dl.get('md5')}")
    pkgtool = dl.get("pkgtool", {})
    val = pkgtool.get("validate", {})
    lst = pkgtool.get("listentries", {})
    a.check(g, "pkgtool_validate_28_ok_0_fail",
            val.get("ok_lines") == 28 and val.get("fail_lines") == 0 and val.get("rc") == 0,
            f"rc={val.get('rc')} ok={val.get('ok_lines')} fail={val.get('fail_lines')}")
    a.check(g, "pkgtool_listentries_14", lst.get("entry_lines") == 14,
            f"entries={lst.get('entry_lines')}")

    # declared metadata files (byte-exact copies from origin/agent-2/p95)
    declared_files = {}
    for name, (want_bytes, want_sha) in RELEASE_DECLARED.items():
        p = args.declared / name
        info = fp(p)
        declared_files[name] = info
        a.check(g, f"declared_{name}_sha256",
                info.get("sha256") == want_sha and info.get("bytes") == want_bytes,
                f"bytes={info.get('bytes')} sha={info.get('sha256')}")
    release_manifest = read_json(args.declared / "release-manifest.json")
    a.check(g, "release_manifest_schema", release_manifest.get("schema") == "dg.ps4-release-single/1",
            str(release_manifest.get("schema")))
    a.check(g, "release_manifest_pkg",
            release_manifest.get("package", {}).get("sha256") == PKG_SHA256
            and release_manifest.get("package", {}).get("bytes") == PKG_BYTES
            and release_manifest.get("package", {}).get("name") == PKG_NAME,
            str(release_manifest.get("package")))
    rm_files = {x["name"]: x for x in release_manifest.get("files", [])}
    for name in ("package-report.json", "build-info.txt", "reproduce.sh"):
        a.check(g, f"release_manifest_file_{name}",
                rm_files.get(name, {}).get("sha256") == RELEASE_DECLARED[name][1]
                and rm_files.get(name, {}).get("bytes") == RELEASE_DECLARED[name][0],
                str(rm_files.get(name)))
    final_delivery = read_json(args.declared / "final_delivery.json")
    a.check(g, "final_delivery_identity",
            final_delivery.get("sha256") == PKG_SHA256 and final_delivery.get("bytes") == PKG_BYTES
            and final_delivery.get("md5") == PKG_MD5 and final_delivery.get("single_file") is True
            and final_delivery.get("split_release") == "0",
            f"sha={final_delivery.get('sha256')} bytes={final_delivery.get('bytes')} split={final_delivery.get('split_release')}")
    a.check(g, "final_delivery_artifact_hashes",
            final_delivery.get("embedded_elf_sha256") == ELF_SHA256
            and final_delivery.get("embedded_elf_bytes") == ELF_BYTES
            and final_delivery.get("embedded_eboot_sha256") == EBOOT_SHA256
            and final_delivery.get("embedded_oelf_sha256") == OELF_SHA256
            and final_delivery.get("prepared_movies_manifest_sha256") == PREPARED_MANIFEST_SHA256
            and final_delivery.get("shader_manifest_sha256") == SHADER_MANIFEST_DECLARED_SHA256
            and final_delivery.get("bundle_manifest_sha256") == BUNDLE_MANIFEST_SHA256
            and final_delivery.get("bundle_reference_file_sha256") == BUNDLE_REFERENCE_SHA256
            and final_delivery.get("bundle_reference_label") == BUNDLE_REFERENCE_LABEL,
            "declared ELF/eboot/oelf/manifest/bundle hashes")
    a.check(g, "final_delivery_source_commit",
            final_delivery.get("source_commit") == "5ad3c14af19980e608cbaf7f840f82773c52d967",
            str(final_delivery.get("source_commit")))
    bom = (args.declared / "reproduce.sh").read_bytes()
    a.check(g, "reproduce_single_file_flags",
            b"repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'" in bom
            and b"PS4_PACKAGE_MODE='full'" in bom and b"PS4_SPLIT_RELEASE='0'" in bom,
            "repo_commit/build mode/split flags in reproduce.sh")
    secret_patterns = {
        "ghp_token": rb"ghp_[A-Za-z0-9]{30,}",
        "github_pat": rb"github_pat_[A-Za-z0-9_]{20,}",
        "aws_akid": rb"AKIA[0-9A-Z]{16}",
        "pem_private": rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    }
    leak_hits = {}
    for name in ("package-report.json", "build-info.txt", "reproduce.sh", "release-manifest.json"):
        blob = (args.declared / name).read_bytes()
        for pat_name, rx in secret_patterns.items():
            if re.search(rx, blob):
                leak_hits[f"{name}:{pat_name}"] = True
    a.check(g, "release_metadata_no_secret_patterns", not leak_hits, str(leak_hits))

    # =====================================================================
    # 2. extracted uroot inventory (hash everything once)
    # =====================================================================
    uroot = args.uroot
    ufiles = {}
    utotal = 0
    for root, _dirs, files in os.walk(uroot):
        for fn in files:
            p = Path(root) / fn
            rel = p.relative_to(uroot).as_posix()
            info = fingerprint(p)
            ufiles[rel] = info
            utotal += info["bytes"]
    observed["uroot"] = {
        "files": len(ufiles), "bytes": utotal,
        "top_dirs": {d: sum(1 for r in ufiles if r.startswith(d + "/"))
                     for d in sorted({r.split('/')[0] for r in ufiles})},
    }
    a.check(g, "uroot_file_count", len(ufiles) == 422, str(len(ufiles)))
    a.check(g, "uroot_total_bytes", utotal == 2762823233, str(utotal))

    # staging reconstruction
    report = read_json(args.declared / "package-report.json")
    staging = report["staging"]
    staged = {f["path"]: f for f in staging["files"]}
    entries = args.entries
    entry_files = {p.name: fp(p) for p in entries.iterdir() if p.is_file()}
    a.check(g, "staging_file_count_423", len(staged) == 423 and staging["file_count"] == 423,
            f"{len(staged)}")
    common = sorted(set(staged) & set(ufiles) - {"sce_sys/icon0.png", "sce_sys/param.sfo"})
    mismatch = [p for p in common if staged[p]["sha256"] != ufiles[p]["sha256"]
                or staged[p]["bytes"] != ufiles[p]["bytes"]]
    a.check(g, "staging_vs_package_common_files_421",
            len(common) == 421 and not mismatch,
            f"common={len(common)} mismatches={mismatch[:5]}")
    a.check(g, "package_extract_extra_keystone",
            "sce_sys/keystone" in ufiles and "sce_sys/keystone" not in staged
            and ufiles["sce_sys/keystone"]["bytes"] == 96,
            str(ufiles.get("sce_sys/keystone")))
    a.check(g, "package_entries_icon0_matches_staging",
            entry_files.get("icon0.png", {}).get("sha256") == staged["sce_sys/icon0.png"]["sha256"]
            and entry_files.get("icon0.png", {}).get("bytes") == staged["sce_sys/icon0.png"]["bytes"] == 38221,
            f"entry={entry_files.get('icon0.png', {}).get('sha256')} staged={staged['sce_sys/icon0.png']['sha256']}")
    a.check(g, "package_param_sfo_regenerated_not_staging_sfo",
            entry_files.get("param.sfo", {}).get("bytes") == 1076
            and staged["sce_sys/param.sfo"]["bytes"] == 504
            and entry_files.get("param.sfo", {}).get("sha256") != staged["sce_sys/param.sfo"]["sha256"],
            f"pkg_sfo=1076B sha={entry_files.get('param.sfo', {}).get('sha256')} "
            f"staging_sfo=504B sha={staged['sce_sys/param.sfo']['sha256']}")
    # parse PARAM.SFO
    sfo = (entries / "param.sfo").read_bytes()
    magic_sfo, ver, keyoff, dataoff, count = struct.unpack_from("<IIIII", sfo, 0)
    fields = {}
    for i in range(count):
        koff, fmt, dlen, dmax, doff = struct.unpack_from("<HHIII", sfo, 0x14 + i * 16)
        key_end = sfo.find(b"\x00", keyoff + koff)
        key = sfo[keyoff + koff:key_end].decode("utf-8", "replace")
        val = sfo[dataoff + doff:dataoff + doff + dlen]
        if fmt == 0x0204:
            fields[key] = val.rstrip(b"\x00").decode("utf-8", "replace")
        elif fmt == 0x0404:
            fields[key] = struct.unpack("<I", val)[0]
        else:
            fields[key] = val.hex()
    observed["param_sfo"] = {"bytes": len(sfo), "sha256": hashlib.sha256(sfo).hexdigest(),
                             "magic": sfo[:4].decode("latin1"), "version": ver,
                             "entry_count": count, "fields": fields}
    a.check(g, "param_sfo_fields",
            fields.get("TITLE_ID") == "DGOD00001" and fields.get("TITLE") == "Drunken Goddess Reflux"
            and fields.get("APP_VER") == "1.00" and fields.get("VERSION") == "1.00"
            and fields.get("CONTENT_ID") == "IV0000-DGOD00001_00-DRUNKENGODDESS00"
            and fields.get("APP_TYPE") == 1 and fields.get("CATEGORY") == "gd"
            and fields.get("PUBTOOLVER") == 42532864
            and fields.get("PUBTOOLINFO", "").startswith("c_date=20270101,"),
            str(fields))
    playgo = (entries / "playgo_manifest.xml").read_bytes()
    chunkdat = (entries / "playgo_chunk.dat").read_bytes()
    a.check(g, "playgo_entries_sizes",
            len(playgo) == 368 and len(chunkdat) == 416,
            f"manifest={len(playgo)} chunkdat={len(chunkdat)}")

    # =====================================================================
    # 3. bundle assets: manifest, reference, 10 packs, 85 loose payloads
    # =====================================================================
    bundle_manifest_path = uroot / "assets/manifest.json"
    bundle = read_json(bundle_manifest_path)
    bundle_fp = ufiles["assets/manifest.json"]
    a.check(g, "bundle_manifest_sha256",
            bundle_fp["sha256"] == BUNDLE_MANIFEST_SHA256 and bundle_fp["bytes"] == BUNDLE_MANIFEST_BYTES,
            f"bytes={bundle_fp['bytes']} sha={bundle_fp['sha256']}")
    a.check(g, "bundle_manifest_equals_declared_copy",
            sha256_file(args.declared / "bundle_manifest.json") == BUNDLE_MANIFEST_SHA256,
            "")
    reference = read_json(args.declared / "bundle_reference.json")
    a.check(g, "bundle_reference_label",
            reference.get("label") == BUNDLE_REFERENCE_LABEL
            and reference.get("build_id") == "game-bundle-v2"
            and reference.get("budget_bytes") == BUNDLE_BUDGET_BYTES,
            f"label={reference.get('label')} build={reference.get('build_id')} budget={reference.get('budget_bytes')}")
    rc = reference.get("counts", {})
    a.check(g, "bundle_reference_counts",
            rc.get("packs") == 10 and rc.get("entries") == 2681 and rc.get("loose_entries") == 85,
            str(rc))
    a.check(g, "bundle_manifest_counts",
            bundle.get("schema") == "dg.asset-manifest/1" and len(bundle.get("packs", [])) == 10
            and len(bundle.get("entries", [])) == 2681,
            f"packs={len(bundle.get('packs', []))} entries={len(bundle.get('entries', []))}")
    pack_bytes = 0
    pack_bad = []
    for p in bundle["packs"]:
        rel = "assets/" + p["path"]
        info = ufiles.get(rel)
        pack_bytes += p["bytes"]
        if not info or info["sha256"] != p["sha256"] or info["bytes"] != p["bytes"]:
            pack_bad.append(rel)
    a.check(g, "bundle_packs_10_hashes",
            len(bundle["packs"]) == 10 and pack_bytes == BUNDLE_PACK_BYTES and not pack_bad,
            f"bytes={pack_bytes} bad={pack_bad}")
    loose = [e for e in bundle["entries"] if e.get("storage") == "loose"]
    loose_bytes = 0
    loose_bad = []
    for e in loose:
        rel = "assets/" + e["path"]
        info = ufiles.get(rel)
        loose_bytes += e["size"]
        if not info or info["sha256"] != e["sha256"] or info["bytes"] != e["size"]:
            loose_bad.append(rel)
    a.check(g, "bundle_loose_85_hashes",
            len(loose) == 85 and loose_bytes == BUNDLE_LOOSE_BYTES and not loose_bad,
            f"loose={len(loose)} bytes={loose_bytes} bad={loose_bad[:5]}")
    a.check(g, "bundle_totals_and_budget",
            pack_bytes + loose_bytes == BUNDLE_TOTAL_BYTES
            and BUNDLE_BUDGET_BYTES - BUNDLE_TOTAL_BYTES == BUNDLE_HEADROOM_BYTES
            and BUNDLE_TOTAL_BYTES <= BUNDLE_BUDGET_BYTES,
            f"total={pack_bytes + loose_bytes} headroom={BUNDLE_BUDGET_BYTES - (pack_bytes + loose_bytes)}")
    observed["bundle"] = {
        "manifest_sha256": bundle_fp["sha256"], "packs": len(bundle["packs"]),
        "pack_bytes": pack_bytes, "entries": len(bundle["entries"]),
        "loose_entries": len(loose), "loose_bytes": loose_bytes,
        "total_bytes": pack_bytes + loose_bytes,
        "headroom_bytes": BUNDLE_BUDGET_BYTES - (pack_bytes + loose_bytes),
        "loose_paths_sample": [e["path"] for e in loose[:3]],
    }

    # =====================================================================
    # 4. shaders
    # =====================================================================
    shader_manifest_path = args.declared / "shader-manifest.json"
    shader_manifest_bytes = shader_manifest_path.read_bytes()
    shader_manifest_lf_sha = hashlib.sha256(shader_manifest_bytes).hexdigest()
    crlf_bytes = (shader_manifest_bytes.replace(b"\n", b"\r\n")
                  if b"\r\n" not in shader_manifest_bytes else shader_manifest_bytes)
    shader_manifest_crlf_sha = hashlib.sha256(crlf_bytes).hexdigest()
    a.check(g, "shader_manifest_crlf_bytes_match_declared_hash",
            shader_manifest_crlf_sha == SHADER_MANIFEST_DECLARED_SHA256
            and len(crlf_bytes) == SHADER_MANIFEST_DECLARED_BYTES,
            f"lf_bytes={len(shader_manifest_bytes)} lf_sha={shader_manifest_lf_sha} "
            f"crlf_bytes={len(crlf_bytes)} crlf_sha={shader_manifest_crlf_sha} declared={SHADER_MANIFEST_DECLARED_SHA256}")
    a.check("evidence_notes", "p92_shader_manifest_git_bytes_match_declared_hash",
            shader_manifest_lf_sha == SHADER_MANIFEST_DECLARED_SHA256,
            f"git_copy_lf_bytes={len(shader_manifest_bytes)} sha={shader_manifest_lf_sha}; "
            f"declared(build-time CRLF) bytes={SHADER_MANIFEST_DECLARED_BYTES} sha={SHADER_MANIFEST_DECLARED_SHA256}; "
            "reports/evidence/p92/shader-manifest.json was LF-normalized on commit without -text")
    shader_manifest = read_json(shader_manifest_path)
    shaders = shader_manifest.get("shaders", [])
    shader_bad = []
    for s in shaders:
        rel = "assets/shaders/" + s["file"]
        info = ufiles.get(rel)
        if not info or info["bytes"] != s["size"] or info["sha256"] != s["sha256"]:
            shader_bad.append(s["file"])
    staged_shader_bad = []
    staged_shaders = [e for e in staging["extras"] if e["path"].startswith("assets/shaders/")]
    smap = {s["file"]: s for s in shaders}
    for e in staged_shaders:
        s = smap.get(e["path"].split("/")[-1])
        if not s or e["sha256"] != s["sha256"] or e["bytes"] != s["size"]:
            staged_shader_bad.append(e["path"])
    a.check(g, "shaders_7_match_manifest",
            len(shaders) == 7 and not shader_bad and len(staged_shaders) == 7 and not staged_shader_bad,
            f"manifest={len(shaders)} bad={shader_bad} staged={len(staged_shaders)} staged_bad={staged_shader_bad}")
    observed["shaders"] = {
        "declared_build_manifest_sha256": SHADER_MANIFEST_DECLARED_SHA256,
        "git_copy_lf_sha256": shader_manifest_lf_sha,
        "git_copy_lf_bytes": len(shader_manifest_bytes),
        "crlf_reconstructed_sha256": shader_manifest_crlf_sha,
        "crlf_reconstructed_bytes": len(crlf_bytes),
        "count": len(shaders),
        "files": [{"file": s["file"], "size": s["size"], "sha256": s["sha256"]} for s in shaders],
    }

    # =====================================================================
    # 5. prepared manifest, payload pairs, layout
    # =====================================================================
    manifest_copies = {}
    for rel in ("assets/prepared_movies_manifest.json",
                "analysis/video/prepared_movies_manifest.json",
                "movies/prepared_movies_manifest.json"):
        info = ufiles.get(rel, {})
        manifest_copies[rel] = {"bytes": info.get("bytes"), "sha256": info.get("sha256")}
        a.check(g, f"manifest_copy_{rel}",
                info.get("bytes") == PREPARED_MANIFEST_BYTES
                and info.get("sha256") == PREPARED_MANIFEST_SHA256,
                f"bytes={info.get('bytes')} sha={info.get('sha256')}")
    a.check(g, "stale_manifest_absent_from_package",
            STALE_MANIFEST_SHA256 not in {v["sha256"] for v in ufiles.values()},
            "no extracted file has stale manifest sha 1df0c144")
    pm = read_json(uroot / "movies/prepared_movies_manifest.json")
    videos = pm.get("videos", [])
    a.check(g, "prepared_manifest_shape",
            pm.get("schema") == "dgps4.prepared-movies.v1" and pm.get("task") == "e10"
            and pm.get("policy") == "uniform720"
            and pm.get("output", {}).get("app0_prefix") == "/app0/movies"
            and pm.get("output", {}).get("name_pattern") == "movie_{index:02d}.mp4"
            and len(videos) == 85 and [v["index"] for v in videos] == list(range(85)),
            f"schema={pm.get('schema')} task={pm.get('task')} policy={pm.get('policy')} videos={len(videos)}")
    summary = pm.get("summary", {})
    a.check(g, "prepared_manifest_summary",
            summary.get("inputs") == 85 and summary.get("outputs") == 85
            and summary.get("passed") == 85 and summary.get("failed") == 0
            and summary.get("actions") == {"transcode": 85} and summary.get("escalated") == 0
            and summary.get("input_bytes") == 484012981
            and summary.get("output_bytes") == 118386369
            and summary.get("output_resolutions") == {"1280x720": 85}
            and summary.get("output_video_profiles") == {"High@L4.0": 85}
            and summary.get("pack_digest_sha256") == "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
            json.dumps({k: summary.get(k) for k in ("inputs", "outputs", "passed", "failed", "actions",
                                                     "escalated", "input_bytes", "output_bytes",
                                                     "output_resolutions", "output_video_profiles",
                                                     "pack_digest_sha256", "wall_seconds")}))
    # recompute pack digest
    lines = []
    for v in videos:
        lines.append(f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t"
                     f"{v['output']['sha256']}\t{v['output']['bytes']}\n")
    pack_digest = hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
    a.check(g, "prepared_manifest_pack_digest_recomputed",
            pack_digest == summary.get("pack_digest_sha256"),
            f"recomputed={pack_digest}")

    # payload pairs
    movie_files = sorted(r for r in ufiles if r.startswith("movies/") and r.endswith(".mp4"))
    video_files = sorted(r for r in ufiles if r.startswith("assets/video/") and r.endswith(".mp4"))
    pair_bad = []
    movies_total = 0
    videos_total = 0
    manifest_bad = []
    for v in videos:
        fn = f"movie_{v['index']:02d}.mp4"
        m_rel = "movies/" + fn
        a_rel = "assets/video/" + fn
        m = ufiles.get(m_rel)
        av = ufiles.get(a_rel)
        want_sha = v["output"]["sha256"]
        want_bytes = v["output"]["bytes"]
        if not m or not av or m["sha256"] != want_sha or av["sha256"] != want_sha \
                or m["bytes"] != want_bytes or av["bytes"] != want_bytes:
            manifest_bad.append(fn)
        if m and av and m["sha256"] != av["sha256"]:
            pair_bad.append(fn)
        if m:
            movies_total += m["bytes"]
        if av:
            videos_total += av["bytes"]
        if v.get("output_relpath") != "movies/" + fn or v.get("app0_path") != "/app0/movies/" + fn:
            manifest_bad.append(fn + ":path")
    a.check(g, "movies_85_payloads",
            len(movie_files) == 85 and movies_total == 118386369,
            f"count={len(movie_files)} bytes={movies_total}")
    a.check(g, "assets_video_85_payloads",
            len(video_files) == 85 and videos_total == 118386369,
            f"count={len(video_files)} bytes={videos_total}")
    a.check(g, "prepared_outputs_match_payloads_both_dirs",
            not manifest_bad and all(
                ufiles[f"movies/movie_{i:02d}.mp4"]["sha256"] == ufiles[f"assets/video/movie_{i:02d}.mp4"]["sha256"]
                for i in range(85)),
            f"manifest_mismatch={manifest_bad[:5]} pair_mismatch={pair_bad[:5]}")
    observed["movies"] = {
        "movies_mp4": len(movie_files), "movies_bytes": movies_total,
        "assets_video_mp4": len(video_files), "assets_video_bytes": videos_total,
        "identical_pairs": sum(1 for i in range(85)
                               if ufiles[f"movies/movie_{i:02d}.mp4"]["sha256"]
                               == ufiles[f"assets/video/movie_{i:02d}.mp4"]["sha256"]),
        "duplicate_payload_bytes": videos_total,
        "manifest_copies": manifest_copies,
        "duplicate_manifest_bytes": PREPARED_MANIFEST_BYTES * 2,
        "total_duplicate_overhead_bytes": videos_total + PREPARED_MANIFEST_BYTES * 2,
        "summary": summary,
    }

    # boot pins
    for rel, (want_b, want_s) in BOOT_PINS.items():
        info = ufiles.get(rel, {})
        a.check(g, f"boot_pin_{rel}",
                info.get("bytes") == want_b and info.get("sha256") == want_s,
                f"bytes={info.get('bytes')} sha={info.get('sha256')}")
    boot_cfg = read_json(uroot / "data/config/boot_config.json")
    a.check(g, "boot_config_hash_matches_bundle_entry",
            ufiles["data/config/boot_config.json"]["sha256"] == "79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2"
            and ufiles["data/config/boot_config.json"]["bytes"] == 43321,
            f"bytes={ufiles['data/config/boot_config.json']['bytes']} sha={ufiles['data/config/boot_config.json']['sha256']}")

    # =====================================================================
    # 6. original pak slices: verify all 85 manifest inputs against original
    #    and parse original logo payloads (ISO-BMFF) directly from the pak
    # =====================================================================
    inventory = read_json(uroot / "analysis/video/video_inventory.json")
    inv_movies = {m["name"]: m for m in inventory.get("movies", [])}
    a.check(g, "video_inventory_85_movies", len(inv_movies) == 85, str(len(inv_movies)))
    pak = args.original_pak
    pak_size = pak.stat().st_size
    input_bad = []
    parsed_originals = {}
    with open(pak, "rb") as pf:
        for v in videos:
            stem = v["filename"][:-4] if v["filename"].lower().endswith(".mp4") else v["filename"]
            inv = inv_movies.get(stem)
            if inv is None:
                input_bad.append(stem + ":missing_inventory")
                continue
            if inv.get("category") != v.get("category"):
                input_bad.append(stem + ":category")
            if inv.get("data_size") != v["input"]["bytes"] or inv.get("sha256") != v["input"]["sha256"]:
                input_bad.append(stem + ":manifest_vs_inventory")
            off = inv.get("data_offset", -1)
            size = inv.get("data_size", 0)
            if off < 0 or off + size > pak_size:
                input_bad.append(stem + ":pak_range")
                continue
            if v.get("input", {}).get("bytes") != size:
                input_bad.append(stem + ":input_bytes")
            # read slice, hash, and parse ISO-BMFF only for logos here (all logos)
            if stem in LOGO_VARIANTS:
                pf.seek(off)
                blob = pf.read(size)
                sha = hashlib.sha256(blob).hexdigest()
                if sha != v["input"]["sha256"]:
                    input_bad.append(stem + ":pak_sha")
                parsed_originals[stem] = {"offset": off, "bytes": size, "sha256": sha,
                                          "mp4": parse_mp4(blob)}
            else:
                h = hashlib.sha256()
                pf.seek(off)
                remaining = size
                while remaining > 0:
                    chunk = pf.read(min(remaining, 4 << 20))
                    if not chunk:
                        break
                    h.update(chunk)
                    remaining -= len(chunk)
                if h.hexdigest() != v["input"]["sha256"]:
                    input_bad.append(stem + ":pak_sha")
    a.check(g, "prepared_inputs_85_match_original_pak_slices",
            not input_bad,
            f"bad={input_bad[:8]} checked=85 original_pak_bytes={pak_size}")
    # verify logo original structure against manifest/boot_config/inventory
    original_logo_evidence = {}
    for stem in LOGO_VARIANTS:
        rec = parsed_originals.get(stem)
        if not rec:
            a.check(g, f"original_logo_{stem}_slice", False, "missing")
            continue
        mp4 = mp4_metadata_summary(rec["mp4"])
        original_logo_evidence[stem] = {
            "pak_offset": rec["offset"], "bytes": rec["bytes"], "sha256": rec["sha256"],
            "mp4": mp4, "mp4_full": {
                "movie": rec["mp4"].get("movie"),
                "video": {k: rec["mp4"]["video"].get(k) for k in
                          ("width", "height", "frames", "fps", "duration_seconds",
                           "has_ctts", "codec_tag", "avcC", "timescale")},
                "audio": {k: rec["mp4"].get("audio", {}).get(k) for k in
                          ("codec_tag", "channels", "sample_rate", "packets", "media_seconds", "timescale")},
                "major_brand": rec["mp4"].get("major_brand"),
                "compatible_brands": rec["mp4"].get("compatible_brands"),
                "top_level_boxes": rec["mp4"].get("top_level_boxes"),
            },
        }
        v = next(x for x in videos if x["filename"].startswith(stem))
        a.check(g, f"original_logo_{stem}_specs",
                mp4["width"] == 1920 and mp4["height"] == 1080
                and mp4["profile_level"] == "High@L4.2" and mp4["frames"] == 973
                and mp4["fps"] == "24/1" and abs(mp4["duration_seconds"] - 40.541667) < 1e-5
                and mp4["has_ctts"] is False
                and mp4["audio_codec_tag"] == "mp4a" and mp4["audio_channels"] == 2
                and mp4["audio_sample_rate"] == 48000,
                json.dumps(mp4))
        boot_media = boot_cfg.get("logo_media", {}).get("movies", {}).get(stem.split("_")[-1], {})
        a.check(g, f"original_logo_{stem}_boot_config_metadata",
                boot_media.get("bytes") == rec["bytes"]
                and boot_media.get("sha256") == rec["sha256"]
                and "1920x1080 H.264 High@L4.2 24fps 973 frames yuv420p" == boot_media.get("video"),
                f"cfg={boot_media.get('bytes')}/{boot_media.get('sha256')} slice={rec['bytes']}/{rec['sha256']}")

    # parse all 85 packaged outputs and verify manifest output specs
    output_specs_bad = []
    parsed_output_summary = {}
    for v in videos:
        rel = "movies/" + f"movie_{v['index']:02d}.mp4"
        blob = (uroot / rel).read_bytes()
        parsed = parse_mp4(blob)
        s = mp4_metadata_summary(parsed)
        parsed_output_summary[rel] = s
        o = v["output"]
        exp_pl = f"{o['profile']}@L{o['level'] // 10}.{o['level'] % 10}"
        problems = []
        if s["width"] != o["width"] or s["height"] != o["height"]:
            problems.append("dims")
        if s["profile_level"] != exp_pl:
            problems.append(f"profile {s['profile_level']} != {exp_pl}")
        if s["frames"] != o["nb_frames"]:
            problems.append(f"frames {s['frames']} != {o['nb_frames']}")
        if s["fps"] != o["fps"]:
            problems.append(f"fps {s['fps']} != {o['fps']}")
        if abs(s["duration_seconds"] - o["duration"]) > 1e-4:
            problems.append(f"duration {s['duration_seconds']} != {o['duration']}")
        if s["has_ctts"] != o.get("has_ctts", False):
            problems.append("ctts")
        if s["faststart"] != o.get("faststart", True):
            problems.append("faststart")
        if v.get("action") != "transcode":
            problems.append("action")
        if problems:
            output_specs_bad.append({"file": rel, "problems": problems})
    a.check(g, "packaged_outputs_85_mp4_specs_match_manifest",
            not output_specs_bad,
            f"bad={output_specs_bad[:5]}")
    observed["packaged_mp4"] = {
        "count": len(parsed_output_summary),
        "all_1280x720_High_L4_0": all(s["width"] == 1280 and s["height"] == 720
                                      and s["profile_level"] == "High@L4.0"
                                      for s in parsed_output_summary.values()),
        "all_faststart": all(s["faststart"] for s in parsed_output_summary.values()),
        "any_ctts": any(s["has_ctts"] for s in parsed_output_summary.values()),
        "logo_outputs": {f"movie_{i:02d}.mp4": parsed_output_summary[f"movies/movie_{i:02d}.mp4"]
                         for i in range(85)
                         if any(v["index"] == i and v["category"] == "Logo" for v in videos)},
        "sample_movie_00": parsed_output_summary["movies/movie_00.mp4"],
    }

    # =====================================================================
    # 7. declared ELF / fSELF chain / token scan
    # =====================================================================
    elf = fp(args.elf)
    eboot = ufiles.get("eboot.bin", {})
    a.check(g, "declared_elf_bytes_sha",
            elf.get("bytes") == ELF_BYTES and elf.get("sha256") == ELF_SHA256,
            f"bytes={elf.get('bytes')} sha={elf.get('sha256')}")
    a.check(g, "packaged_eboot_bytes_sha",
            eboot.get("bytes") == EBOOT_BYTES and eboot.get("sha256") == EBOOT_SHA256,
            f"bytes={eboot.get('bytes')} sha={eboot.get('sha256')}")
    eboot_blob = (uroot / "eboot.bin").read_bytes()
    a.check(g, "eboot_self_magic_and_size",
            eboot_blob[:4] == b"\x4f\x15\x3d\x1d" and len(eboot_blob) == EBOOT_BYTES,
            f"magic={eboot_blob[:4].hex()} bytes={len(eboot_blob)}")
    repro2_oelf = args.repro_dir / "repro2.oelf"
    repro2_eboot = args.repro_dir / "repro2.eboot.bin"
    alt_oelf = args.repro_dir / "repro.oelf"
    alt_eboot = args.repro_dir / "repro.eboot.bin"
    r2o = fp(repro2_oelf)
    r2e = fp(repro2_eboot)
    ao = fp(alt_oelf)
    ae = fp(alt_eboot)
    a.check(g, "fself_repro_same_path_oelf_byte_exact",
            r2o.get("bytes") == OELF_BYTES and r2o.get("sha256") == OELF_SHA256,
            f"bytes={r2o.get('bytes')} sha={r2o.get('sha256')}")
    a.check(g, "fself_repro_same_path_eboot_byte_exact",
            r2e.get("bytes") == EBOOT_BYTES and r2e.get("sha256") == EBOOT_SHA256,
            f"bytes={r2e.get('bytes')} sha={r2e.get('sha256')}")
    a.check(g, "fself_repro_alt_path_differs_proving_path_dependence",
            ao.get("sha256") == ALT_REPRO_OELF_SHA256
            and ae.get("sha256") == ALT_REPRO_EBOOT_SHA256,
            f"oelf={ao.get('sha256')} eboot={ae.get('sha256')}")
    pos = eboot_blob.find(EBOOT_EMBEDDED_PATH.encode("ascii"))
    a.check(g, "eboot_embeds_exact_build_input_path",
            pos == EBOOT_EMBEDDED_PATH_OFFSET,
            f"offset={hex(pos) if pos >= 0 else pos} want={hex(EBOOT_EMBEDDED_PATH_OFFSET)} text={EBOOT_EMBEDDED_PATH}")
    elf_blob = args.elf.read_bytes()
    a.check(g, "elf_header_sanity",
            elf_blob[:4] == b"\x7fELF" and elf_blob[4] == 2 and elf_blob[5] == 1
            and struct.unpack_from("<H", elf_blob, 18)[0] == 62,
            f"class={elf_blob[4]} data={elf_blob[5]} machine={struct.unpack_from('<H', elf_blob, 18)[0]}")

    tokens = [
        b"/app0/movies", b"/app0/assets/shaders", b"/app0/assets/video",
        b"prepared_movies_manifest.json",
        b"analysis/video/prepared_movies_manifest.json",
        b"/app0/movies/prepared_movies_manifest.json",
        b"/app0/assets/prepared_movies_manifest.json",
        b"/app0/prepared_movies_manifest.json",
        b"PS4 decode hook factory returned null",
        b"DG_VIDEO_ENABLE_OPENH264=OFF",
        b"DG_VIDEO_ENABLE_OPENH264=ON",
        b"DG_VIDEO_ENABLE_FFMPEG=OFF",
        b"DG_VIDEO_ENABLE_FFMPEG=ON",
        b"OpenH264 software decode hook not compiled",
        b"FFmpeg software decode hook is not compiled",
        b"no software decoder (FFmpeg or OpenH264) is built",
        b"avcodec_open2", b"avformat_open_input", b"avcodec_", b"avformat_",
        b"FFmpeg avcodec_open2 failed", b"FFmpeg avformat_open_input failed",
        b"WelsCreateDecoder", b"Wels", b"OpenH264", b"FFmpeg",
        b"PS4 decode hook open failed",
        b"src/ps4_app/runtime_engine.cpp",
        b"src/bootslice/boot_slice.cpp",
        b"src/runtime/video_service.cpp",
        b"C:/", b"C:\\", b"Program Files", b"Users", b"dgps4-",
        b"5ad3c14a",
    ]
    elf_counts = {t.decode("latin1"): count_bytes(elf_blob, t) for t in tokens}
    eboot_counts = {t.decode("latin1"): count_bytes(eboot_blob, t) for t in tokens}
    src_paths = sorted(set(m.decode("latin1") for m in
                           re.findall(rb"src/[A-Za-z0-9_./-]{3,80}\.(?:cpp|h)", elf_blob)))
    host_paths_elf = sorted(set(m.decode("latin1") for m in
                                re.findall(rb"[A-Za-z]:[\\/][ -~]{3,140}", elf_blob)))
    host_paths_eboot = sorted(set(m.decode("latin1") for m in
                                  re.findall(rb"[A-Za-z]:[\\/][ -~]{3,140}", eboot_blob)))
    leaks = {}
    for label, blob in (("elf", elf_blob), ("eboot", eboot_blob)):
        for pat_name, rx in secret_patterns.items():
            if re.search(rx, blob):
                leaks[f"{label}:{pat_name}"] = True
    observed["elf"] = {
        "bytes": len(elf_blob), "sha256": hashlib.sha256(elf_blob).hexdigest(),
        "header": {"class": elf_blob[4], "data": elf_blob[5],
                   "e_type": struct.unpack_from("<H", elf_blob, 16)[0],
                   "machine": struct.unpack_from("<H", elf_blob, 18)[0],
                   "entry": hex(struct.unpack_from("<Q", elf_blob, 24)[0]),
                   "phnum": struct.unpack_from("<H", elf_blob, 56)[0],
                   "shnum": struct.unpack_from("<H", elf_blob, 60)[0]},
        "token_counts": elf_counts,
        "source_paths_found": src_paths,
        "host_paths": host_paths_elf,
        "secret_pattern_hits": leaks,
    }
    observed["eboot"] = {
        "bytes": len(eboot_blob), "sha256": hashlib.sha256(eboot_blob).hexdigest(),
        "token_counts": eboot_counts,
        "host_paths": host_paths_eboot,
        "embedded_build_path_offset": pos,
    }
    a.check(g, "elf_token_surface_v21",
            elf_counts["/app0/movies"] == 1 and elf_counts["/app0/assets/video"] == 0
            and elf_counts["prepared_movies_manifest.json"] == 6
            and elf_counts["PS4 decode hook factory returned null"] == 1
            and elf_counts["DG_VIDEO_ENABLE_OPENH264=OFF"] == 1
            and elf_counts["DG_VIDEO_ENABLE_OPENH264=ON"] == 1
            and elf_counts["WelsCreateDecoder"] == 0 and elf_counts["Wels"] == 0
            and elf_counts["avcodec_open2"] == 0 and elf_counts["avformat_open_input"] == 0
            and elf_counts["avcodec_"] == 0 and elf_counts["avformat_"] == 0
            and elf_counts["FFmpeg avcodec_open2 failed"] == 0
            and elf_counts["FFmpeg avformat_open_input failed"] == 0
            and elf_counts["C:/"] == 0 and elf_counts["C:\\"] == 0
            and elf_counts["dgps4-"] == 0 and elf_counts["5ad3c14a"] == 0,
            json.dumps({k: elf_counts[k] for k in (
                "/app0/movies", "/app0/assets/video", "prepared_movies_manifest.json",
                "PS4 decode hook factory returned null", "DG_VIDEO_ENABLE_OPENH264=OFF",
                "DG_VIDEO_ENABLE_OPENH264=ON", "WelsCreateDecoder", "avcodec_open2",
                "avformat_open_input", "avcodec_", "avformat_", "C:/", "dgps4-",
                "5ad3c14a")}))
    a.check(g, "elf_no_source_path_leak",
            "src/ps4_app/runtime_engine.cpp" not in src_paths
            and "src/bootslice/boot_slice.cpp" not in src_paths
            and "src/runtime/video_service.cpp" not in src_paths,
            f"src_paths={src_paths}")
    a.check(g, "elf_eboot_no_secret_pattern_hits", not leaks, str(leaks))
    a.check(g, "eboot_single_embedded_path_disclosure",
            host_paths_eboot == [EBOOT_EMBEDDED_PATH] and elf_counts["C:/"] == 0
            and eboot_counts["dgps4-"] == 1,
            f"eboot_host_paths={host_paths_eboot}")

    # =====================================================================
    # 8. original exe GetLocalizedLogoMovie + language matrix parity
    # =====================================================================
    exe = args.original_exe
    exe_fp = fp(exe)
    a.check(g, "original_exe_bytes_sha",
            exe_fp.get("bytes") == ORIGINAL_EXE_BYTES and exe_fp.get("sha256") == ORIGINAL_EXE_SHA256,
            f"bytes={exe_fp.get('bytes')} sha={exe_fp.get('sha256')}")
    pe_data, pe = parse_pe(exe)
    fn_off = pe_off(pe, ORIGINAL_LOGO_SELECTOR_VA)
    literals = {name: pe_wstr(pe_data, pe, va, 32) for name, va in ORIGINAL_LOGO_SELECTOR_LITERALS.items()}
    fn_sha = hashlib.sha256(pe_data[fn_off:fn_off + ORIGINAL_LOGO_SELECTOR_LEN]).hexdigest()
    observed["original_logo_selector"] = {
        "exe_sha256": exe_fp.get("sha256"), "image_base": hex(pe["image_base"]),
        "function_va": hex(ORIGINAL_LOGO_SELECTOR_VA),
        "function_rva": hex(ORIGINAL_LOGO_SELECTOR_RVA),
        "function_file_offset": hex(fn_off),
        "function_len": ORIGINAL_LOGO_SELECTOR_LEN,
        "function_bytes_sha256": fn_sha,
        "literals": literals,
        "rule_evidence": {
            "starts_with": "0x144e48959 compares language with UTF-16 'ja' (len 2) via 0x14117b870 -> 0x1411a9210 (ASCII case-insensitive) then loads [this+0x348] (JP)",
            "starts_with_2": "0x144e48983 compares language with UTF-16 'zh-Hans' (len 7) -> [this+0x358] (SC)",
            "wcsicmp": "0x1411a8eb0 compares full UTF-16 strings (ASCII case-insensitive via lowercase table) against 'zh-CN' and 'zh-SG' -> SC",
            "default": "loads [this+0x350] (EN); null JP/SC pointer falls back to [this+0x350] (EN)",
        },
    }
    a.check(g, "original_logo_selector_literals",
            literals.get("ja") == "ja" and literals.get("zh-Hans") == "zh-Hans"
            and literals.get("zh-CN") == "zh-CN" and literals.get("zh-SG") == "zh-SG"
            and fn_off == ORIGINAL_LOGO_SELECTOR_FILE_OFF,
            f"off={hex(fn_off) if fn_off else None} literals={literals} fn_sha={fn_sha}")

    # =====================================================================
    # 9. fix09 parity contract checks (truthful gaps in shipped v2.1)
    # =====================================================================
    pg = "fix09_parity"
    # 9.1 single /app0/movies layout
    a.check(pg, "single_app0_movies_layout",
            len(video_files) == 0 and len(movie_files) == 85 and len(manifest_copies) == 1,
            f"movies_mp4={len(movie_files)} assets_video_mp4={len(video_files)} "
            f"manifest_copies={len(manifest_copies)} duplicate_overhead_bytes="
            f"{videos_total + PREPARED_MANIFEST_BYTES * 2}")
    a.check(pg, "no_duplicate_loose_movies_in_staging",
            len([e for e in staging["extras"] if e["path"].startswith("movies/")]) == 0
            and len([e for e in staging["assets"] if e["kind"] == "loose"]) == 0,
            f"staging_extras_movies={len([e for e in staging['extras'] if e['path'].startswith('movies/')])} "
            f"staging_assets_loose={len([e for e in staging['assets'] if e['kind'] == 'loose'])} "
            f"staging_assets_manifest={len([e for e in staging['assets'] if e['kind'] == 'manifest'])}")
    a.check(pg, "single_prepared_manifest_copy",
            len(manifest_copies) == 1,
            f"copies={list(manifest_copies)}")
    # root cause: bundle manifest 85 loose entries are video/movie_XX.mp4 under /app0/assets
    loose_video = [e["path"] for e in loose if e.get("path", "").startswith("video/")]
    a.check(pg, "bundle_manifest_no_loose_video_entries",
            len(loose_video) == 0,
            f"bundle_manifest_loose_video_entries={len(loose_video)} sample={loose_video[:2]} "
            "(requires AssetRegistry::validate_loose_on_mount=false or bundle manifest relocation)")
    # 9.2 in-tree manifest canonical
    in_tree_manifest = args.repo / "analysis/video/prepared_movies_manifest.json"
    if in_tree_manifest.is_file():
        it_sha = sha256_file(in_tree_manifest)
        it_bytes = in_tree_manifest.stat().st_size
    else:
        it_sha, it_bytes = None, None
    a.check(pg, "in_tree_prepared_manifest_canonical",
            it_sha == PREPARED_MANIFEST_SHA256,
            f"branch_manifest_bytes={it_bytes} branch_manifest_sha={it_sha} "
            f"canonical={PREPARED_MANIFEST_SHA256} (owner fix09 28aa3efd has canonical; main c51e2131 stale)")
    # 9.3 boot language rule from source (must match original)
    boot_seq = args.repo / "src/gameplay/boot_sequence.cpp"
    boot_src = boot_seq.read_text(encoding="utf-8", errors="replace") if boot_seq.is_file() else ""
    m = re.search(r"LogoVariant logo_variant_for_language\s*\([^)]*\)\s*\{(.*?)\n\}", boot_src, re.S)
    fn_body = m.group(1) if m else ""
    source_exact_only = ('iequals(language_code, "ja")' in fn_body
                         and 'iequals(language_code, "zh-Hans")' in fn_body
                         and fn_body.count("iequals(") == 2)
    matrix = []
    mismatches = []
    for code in LANG_MATRIX:
        orig = original_logo_variant(code)
        port = port_logo_variant(code)
        matrix.append({"code": code, "original": orig, "port": port, "match": orig == port})
        if orig != port:
            mismatches.append(code)
    observed["logo_language_matrix"] = {
        "original_rule": "ci prefix 'ja' -> JP; ci prefix 'zh-Hans' -> SC; ci equal 'zh-CN'/'zh-SG' -> SC; else EN (null JP/SC falls back to EN)",
        "port_source_rule": "exact ci 'ja' -> JP; exact ci 'zh-Hans' -> SC; else EN",
        "source_exact_only_detected": source_exact_only,
        "matrix": matrix,
        "mismatch_codes": mismatches,
    }
    a.check(pg, "boot_logo_language_rule_matches_original",
            source_exact_only and not mismatches,
            f"source_exact_only={source_exact_only} mismatches={mismatches}")
    data_map = boot_cfg.get("logo_variant_for_language", {})
    a.check(pg, "boot_config_logo_map_covers_original_culture_variants",
            all(k in data_map for k in ("ja-JP", "zh-CN", "zh-SG", "zh-Hans-CN")),
            f"boot_config_map_keys={sorted(data_map.keys())} (15 canonical UI languages only)")
    # 9.4 boot timing / duration
    lm = boot_cfg.get("logo_media", {})
    ts = boot_cfg.get("timing_seconds", {})
    nt = boot_cfg.get("notice_timeline", {})
    a.check(pg, "boot_logo_timing_matches_original",
            abs(lm.get("movie_duration_seconds", 0) - 40.541667) < 1e-6
            and abs(ts.get("logo_fallback_duration_seconds", 0) - 40.541667) < 1e-6
            and abs(nt.get("total_seconds", 0) - 5.5) < 1e-6
            and abs(nt.get("fade_in_seconds", 0) - 0.5) < 1e-6
            and abs(nt.get("hold_seconds", 0) - 4.5) < 1e-6
            and abs(nt.get("fade_out_seconds", 0) - 0.5) < 1e-6,
            f"logo_media={lm.get('movie_duration_seconds')} fallback={ts.get('logo_fallback_duration_seconds')} "
            f"notice_total={nt.get('total_seconds')} fade_in={nt.get('fade_in_seconds')} hold={nt.get('hold_seconds')} fade_out={nt.get('fade_out_seconds')}")
    # 9.5 packaged logo payloads vs original 1080p (uniform720)
    port_logo_specs = {}
    for i, stem in enumerate(LOGO_VARIANTS):
        idx = next(v["index"] for v in videos if v["filename"].startswith(stem))
        s = parsed_output_summary[f"movies/movie_{idx:02d}.mp4"]
        port_logo_specs[stem] = {"index": idx, "output_relpath": f"movies/movie_{idx:02d}.mp4", **s}
    same_spec = all(s["width"] == 1920 and s["height"] == 1080 and s["profile_level"] == "High@L4.2"
                    for s in port_logo_specs.values())
    a.check(pg, "packaged_logo_payload_matches_original_encoding",
            same_spec,
            f"port={ {k: (v['width'], v['height'], v['profile_level'], v['duration_seconds']) for k, v in port_logo_specs.items()} } "
            "original=(1920,1080,High@L4.2,40.541667)")
    a.check(pg, "packaged_logo_duration_frames_fps_match_original",
            all(s["frames"] == 973 and s["fps"] == "24/1"
                and abs(s["duration_seconds"] - 40.541667) < 1e-5
                and s["audio_codec_tag"] == "mp4a" and s["audio_channels"] == 2
                and s["audio_sample_rate"] == 48000 and s["faststart"] and not s["has_ctts"]
                for s in port_logo_specs.values()),
            json.dumps({k: {"frames": v["frames"], "fps": v["fps"], "dur": v["duration_seconds"],
                            "audio": [v["audio_codec_tag"], v["audio_channels"], v["audio_sample_rate"]],
                            "faststart": v["faststart"], "ctts": v["has_ctts"]}
                        for k, v in port_logo_specs.items()}))
    # 9.6 boot_config metadata hashes vs packaged payload hashes
    boot_cfg_hash_match = {}
    for i, stem in enumerate(LOGO_VARIANTS):
        variant = stem.split("_")[-1]
        idx = next(v["index"] for v in videos if v["filename"].startswith(stem))
        out_info = ufiles[f"movies/movie_{idx:02d}.mp4"]
        cfg_info = lm.get("movies", {}).get(variant, {})
        boot_cfg_hash_match[variant] = {
            "boot_config_bytes": cfg_info.get("bytes"), "boot_config_sha256": cfg_info.get("sha256"),
            "packaged_bytes": out_info.get("bytes"), "packaged_sha256": out_info.get("sha256"),
            "match": cfg_info.get("sha256") == out_info.get("sha256")
                     and cfg_info.get("bytes") == out_info.get("bytes"),
        }
    a.check(pg, "boot_config_logo_hashes_match_packaged_payloads",
            all(x["match"] for x in boot_cfg_hash_match.values()),
            json.dumps(boot_cfg_hash_match))
    # 9.7 boot slice player actually opens/decodes a movie file (not timer only)
    boot_slice = args.repo / "src/bootslice/boot_slice.cpp"
    bs_src = boot_slice.read_text(encoding="utf-8", errors="replace") if boot_slice.is_file() else ""
    mplay = re.search(r"bool ConvertedBootMediaPlayer::play\s*\([^)]*\)\s*\{(.*?)\n\}", bs_src, re.S)
    play_body = mplay.group(1) if mplay else ""
    opens_file = bool(re.search(r"fopen|ifstream|open\s*\(|createPs4VideoDecodeHook|VideoService|decode", play_body))
    a.check(pg, "boot_media_player_opens_decodes_packaged_mp4",
            opens_file,
            f"play_body_len={len(play_body)} opens_or_decodes={opens_file}; "
            "ConvertedBootMediaPlayer only matches metadata URI and advances elapsed timer "
            "(detail field itself says payload_present=false)")
    # 9.8 real decoder compiled in the shipped ELF
    real_decoder_compiled = (
        elf_counts["WelsCreateDecoder"] > 0 or elf_counts["Wels"] > 0
        or elf_counts["avcodec_open2"] > 0 or elf_counts["avformat_open_input"] > 0)
    a.check(pg, "package_elf_has_real_ps4_video_decoder",
            real_decoder_compiled,
            f"WelsCreateDecoder={elf_counts['WelsCreateDecoder']} Wels={elf_counts['Wels']} "
            f"avcodec_open2={elf_counts['avcodec_open2']} avformat_open_input={elf_counts['avformat_open_input']} "
            f"FFmpeg_avcodec_open2_failed_str={elf_counts['FFmpeg avcodec_open2 failed']} "
            f"decode_hook_factory_null_str={elf_counts['PS4 decode hook factory returned null']} "
            f"DG_VIDEO_ENABLE_OPENH264=OFF_str={elf_counts['DG_VIDEO_ENABLE_OPENH264=OFF']} "
            f"(both software decoder hooks uncompiled at build time)")
    # 9.9 bootstrap staging duplicate / movies lookup policy checks (root-cause code)
    app_assets = args.repo / "src/runtime/app_assets.cpp"
    app_src = app_assets.read_text(encoding="utf-8", errors="replace") if app_assets.is_file() else ""
    a.check(pg, "runtime_validate_loose_on_mount_disabled",
            "validate_loose_on_mount = false" in app_src,
            "src/runtime/app_assets.cpp still sets options.validate_loose_on_mount = true; "
            "bundle manifest loose paths video/movie_XX.mp4 require /app0/assets/video")
    observed["fix09_package_evidence"] = {
        "movies_layout": {
            "canonical_payload_dir": "/app0/movies",
            "canonical_payload_count": len(movie_files),
            "duplicate_payload_dir": "/app0/assets/video",
            "duplicate_payload_count": len(video_files),
            "duplicate_payload_bytes": videos_total,
            "manifest_copies": manifest_copies,
            "duplicate_overhead_bytes": videos_total + PREPARED_MANIFEST_BYTES * 2,
            "staging_extras_movies": len([e for e in staging["extras"] if e["path"].startswith("movies/")]),
            "staging_assets_loose": len([e for e in staging["assets"] if e["kind"] == "loose"]),
        },
        "boot_logo": {
            "original_logos": original_logo_evidence,
            "port_logos": port_logo_specs,
            "boot_config": {
                "logo_movies": boot_cfg.get("logo_movies"),
                "logo_media_movie_duration_seconds": lm.get("movie_duration_seconds"),
                "logo_media_originals": lm.get("movies"),
                "logo_media_hashes_vs_packaged": boot_cfg_hash_match,
                "timing_seconds": ts,
                "notice_timeline_total_seconds": nt.get("total_seconds"),
                "logo_variant_for_language": data_map,
                "logo_variant_rule": boot_cfg.get("logo_variant_rule"),
            },
            "source_files": {
                "boot_sequence": str(boot_seq),
                "boot_slice": str(boot_slice),
                "app_assets": str(app_assets),
            },
        },
    }

    # =====================================================================
    # summary / output
    # =====================================================================
    summary = a.summary()
    result = {
        "schema": SCHEMA,
        "tool": "tools/ps4/p93/agent41/audit_p93_final_pkg.py",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": "PASS_INTEGRITY" if not a.integrity_failures() else "FAIL_INTEGRITY",
        "fix09_parity_verdict": "PASS" if not a.parity_failures() else "OPEN_GAPS",
        "inputs": {
            "package": observed.get("package"),
            "elf": {"bytes": elf.get("bytes"), "sha256": elf.get("sha256")},
            "eboot": {"bytes": eboot.get("bytes"), "sha256": eboot.get("sha256")},
            "oelf": {"bytes": OELF_BYTES, "sha256": OELF_SHA256},
            "uroot_files": len(ufiles),
            "uroot_bytes": utotal,
            "declared_files": declared_files,
        },
        "summary": summary,
        "observed": observed,
        "checks": a.checks,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"verdict={result['verdict']} fix09_parity={result['fix09_parity_verdict']} "
          f"checks={summary['passed']}/{summary['total']} "
          f"integrity_failed={len(a.integrity_failures())} parity_failed={len(a.parity_failures())} "
          f"out={out_path} bytes={out_path.stat().st_size}")
    for c in a.integrity_failures():
        print(f"  INTEGRITY FAIL {c['group']}.{c['name']}: {c['detail']}")
    for c in a.parity_failures():
        print(f"  PARITY GAP {c['group']}.{c['name']}: {c['detail'][:400]}")
    if a.integrity_failures():
        return 1
    if args.strict and a.parity_failures():
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
