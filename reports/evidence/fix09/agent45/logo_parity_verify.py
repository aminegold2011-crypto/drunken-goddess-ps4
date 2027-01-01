#!/usr/bin/env python3
"""fix09 helper (agent-45) — independent boot-logo EN/JP/SC parity verification.

Reads the ORIGINAL shipping build directly from C:\\dgps4-cache\\original
(PUKEY_GODDESS_SHOT_TRICK-Windows.pak at the data_offset/data_size recorded in
analysis/video/video_inventory.json), verifies the three localized boot-logo
MP4 slices by sha256, parses their ISO-BMFF boxes with a stdlib-only parser
(faststart order, mvhd/mdhd duration, tkhd dimensions, avc1/avcC profile+level,
stts frame count/fps, mp4a/esds AAC-LC/48 kHz/stereo) and cross-checks:

  * analysis/video/video_inventory.json (original media inventory)
  * data/config/boot_config.json (logo_movies + logo_media)
  * the canonical prepared manifest (uniform720, 370f53cf...)
  * the stale in-tree prepared manifest (action policy, 1df0c144...)
  * optional boot-slice summary.json (logo selection + playback timer timing)

No original media is written to disk or committed; slices stay in memory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

CANONICAL_MANIFEST_SHA256 = (
    "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
)
STALE_MANIFEST_SHA256 = (
    "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
)
LOGO_NAMES = {
    "EN": "T_PRERENDER_OP_EN",
    "JP": "T_PRERENDER_OP_JP",
    "SC": "T_PRERENDER_OP_SC",
}
EXPECTED_ORIGINAL = {
    "width": 1920,
    "height": 1080,
    "video_codec": "h264",
    "profile": "High",
    "level": 42,
    "pix_fmt": "yuv420p",
    "fps": "24/1",
    "nb_frames": 973,
    "duration": 40.541667,
    "faststart": True,
    "audio_codec": "aac",
    "audio_profile": "LC",
    "audio_sample_rate": 48000,
    "audio_channels": 2,
    "audio_duration": 40.541667,
    "audio_nb_frames": 1902,
}
EXPECTED_ORIGINAL_BYTES = {
    "EN": (83715183, "3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423"),
    "JP": (83685215, "d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57"),
    "SC": (53918832, "a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a"),
}
PROFILE_NAMES = {
    66: "Baseline",
    77: "Main",
    88: "Extended",
    100: "High",
    110: "High 10",
    122: "High 4:2:2",
    244: "High 4:4:4 Predictive",
}
AAC_AOT_NAMES = {
    1: "AAC Main",
    2: "AAC-LC",
    3: "AAC SSR",
    4: "AAC LTP",
    5: "HE-AAC",
    29: "HE-AACv2",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# Minimal ISO-BMFF box parser (enough for the boot logo movie metadata)
# ---------------------------------------------------------------------------
class Box:
    __slots__ = ("type", "start", "payload", "end", "size")

    def __init__(self, btype: str, start: int, payload: int, end: int) -> None:
        self.type = btype
        self.start = start
        self.payload = payload
        self.end = end
        self.size = end - start


def iter_boxes(data: bytes, start: int, end: int, limit: int = 64):
    off = start
    count = 0
    while off + 8 <= end and count < limit:
        size, raw_type = struct.unpack_from(">I4s", data, off)
        btype = raw_type.decode("latin-1")
        header = 8
        if size == 1:
            if off + 16 > end:
                break
            size = struct.unpack_from(">Q", data, off + 8)[0]
            header = 16
        elif size == 0:
            size = end - off
        if size < header or off + size > end:
            raise ValueError(f"invalid box {btype!r} at {off} size {size}")
        yield Box(btype, off, off + header, off + size)
        off += size
        count += 1


def find_box(data: bytes, parent: Box, btype: str):
    for box in iter_boxes(data, parent.payload, parent.end):
        if box.type == btype:
            return box
    return None


def find_path(data: bytes, parent: Box, path: list[str]):
    box = parent
    for name in path:
        if box is None:
            return None
        box = find_box(data, box, name)
    return box


def full_box_version_flags(data: bytes, box: Box):
    ver = data[box.payload]
    flags = int.from_bytes(data[box.payload + 1:box.payload + 4], "big")
    return ver, flags


def parse_mvhd(data: bytes, box: Box):
    ver, _ = full_box_version_flags(data, box)
    p = box.payload + 4
    if ver == 1:
        timescale, duration = struct.unpack_from(">IQ", data, p + 16)
    else:
        timescale, duration = struct.unpack_from(">II", data, p + 8)
    return {
        "version": ver,
        "timescale": timescale,
        "duration_units": duration,
        "duration_seconds": round(duration / timescale, 6) if timescale else 0.0,
    }


def parse_tkhd(data: bytes, box: Box):
    ver, _ = full_box_version_flags(data, box)
    # width/height (16.16 fixed) are the final 8 payload bytes in both versions.
    w_fixed, h_fixed = struct.unpack_from(">II", data, box.end - 8)
    if ver == 1:
        track_id = struct.unpack_from(">I", data, box.payload + 4 + 16)[0]
    else:
        track_id = struct.unpack_from(">I", data, box.payload + 4 + 8)[0]
    return {
        "version": ver,
        "track_id": track_id,
        "width": w_fixed >> 16,
        "height": h_fixed >> 16,
    }


def parse_mdhd(data: bytes, box: Box):
    ver, _ = full_box_version_flags(data, box)
    if ver == 1:
        timescale, duration = struct.unpack_from(">IQ", data, box.payload + 4 + 16)
    else:
        timescale, duration = struct.unpack_from(">II", data, box.payload + 4 + 8)
    return {
        "timescale": timescale,
        "duration_units": duration,
        "duration_seconds": round(duration / timescale, 6) if timescale else 0.0,
    }


def parse_stts(data: bytes, box: Box):
    entry_count = struct.unpack_from(">I", data, box.payload + 4)[0]
    total = 0
    deltas = set()
    runs = []
    off = box.payload + 8
    for _ in range(entry_count):
        count, delta = struct.unpack_from(">II", data, off)
        off += 8
        total += count
        deltas.add(delta)
        if len(runs) < 4:
            runs.append([count, delta])
    return {
        "entry_count": entry_count,
        "sample_count": total,
        "deltas": sorted(deltas),
        "runs_head": runs,
    }


def parse_avcc(data: bytes, box: Box):
    p = box.payload
    return {
        "configuration_version": data[p],
        "profile_idc": data[p + 1],
        "profile": PROFILE_NAMES.get(data[p + 1], f"idc-{data[p + 1]}"),
        "level_idc": data[p + 3],
        "level": data[p + 3] / 10.0,
    }


def _read_desc(data: bytes, off: int):
    tag = data[off]
    off += 1
    size = 0
    for _ in range(4):
        b = data[off]
        off += 1
        size = (size << 7) | (b & 0x7F)
        if not (b & 0x80):
            break
    return tag, off, off + size


def parse_esds(data: bytes, box: Box):
    p = box.payload + 4  # skip version/flags
    end = box.end
    object_type_indication = None
    audio_object_type = None
    tag, pstart, pend = _read_desc(data, p)
    if tag == 0x03:  # ES_Descriptor
        flags = data[pstart + 2]
        q = pstart + 3
        if flags & 0x80:
            q += 2
        if flags & 0x40:
            q += 1 + data[q]
        if flags & 0x20:
            q += 2
        tag2, pstart, pend = _read_desc(data, q)
        if tag2 == 0x04:  # DecoderConfigDescriptor
            object_type_indication = data[pstart]
            q2 = pstart + 13
            tag3, q3start, q3end = _read_desc(data, q2)
            if tag3 == 0x05 and q3end <= end:
                bits = (data[q3start] << 8) | data[q3start + 1]
                aot = (bits >> 11) & 0x1F
                if aot == 31:
                    aot = 32 + ((bits >> 6) & 0x3F)
                audio_object_type = aot
    return {
        "object_type_indication": object_type_indication,
        "audio_object_type": audio_object_type,
        "audio_object_type_name": AAC_AOT_NAMES.get(audio_object_type, "unknown"),
    }


def parse_mp4(data: bytes) -> dict:
    top = list(iter_boxes(data, 0, len(data)))
    order = [b.type for b in top]
    top_detail = []
    for b in top:
        top_detail.append({"type": b.type, "size": b.size, "offset": b.start})
    moov = next((b for b in top if b.type == "moov"), None)
    mdat = next((b for b in top if b.type == "mdat"), None)
    ftyp = next((b for b in top if b.type == "ftyp"), None)
    out = {
        "file_bytes": len(data),
        "top_level_boxes": order,
        "top_level_box_detail": top_detail,
        "moov_before_mdat": bool(moov and mdat and moov.start < mdat.start),
        "faststart": bool(moov and mdat and moov.start < mdat.start),
    }
    if ftyp is not None:
        out["ftyp"] = {
            "major_brand": data[ftyp.payload:ftyp.payload + 4].decode("latin-1"),
            "minor_version": struct.unpack_from(">I", data, ftyp.payload + 4)[0],
        }
    if moov is None:
        raise ValueError("no moov box")
    mvhd = find_box(data, moov, "mvhd")
    if mvhd is not None:
        out["mvhd"] = parse_mvhd(data, mvhd)
    tracks = []
    for trak in (b for b in iter_boxes(data, moov.payload, moov.end) if b.type == "trak"):
        tkhd = find_box(data, trak, "tkhd")
        mdia = find_box(data, trak, "mdia")
        info = {"tkhd": parse_tkhd(data, tkhd) if tkhd else None}
        edts = find_box(data, trak, "edts")
        elst = find_box(data, edts, "elst") if edts is not None else None
        if elst is not None:
            ver, _ = full_box_version_flags(data, elst)
            count = struct.unpack_from(">I", data, elst.payload + 4)[0]
            off = elst.payload + 8
            edits = []
            for _ in range(count):
                if ver == 1:
                    seg_dur, media_time = struct.unpack_from(">Qq", data, off)
                    off += 16
                else:
                    seg_dur, media_time = struct.unpack_from(">Ii", data, off)
                    off += 8
                rate = struct.unpack_from(">I", data, off)[0]
                off += 4
                edits.append({"segment_duration": seg_dur, "media_time": media_time, "rate": rate})
            info["elst"] = {"version": ver, "entries": edits}
        if mdia is not None:
            mdhd = find_box(data, mdia, "mdhd")
            hdlr = find_box(data, mdia, "hdlr")
            handler = None
            if hdlr is not None:
                handler = data[hdlr.payload + 8:hdlr.payload + 12].decode("latin-1")
            info["handler"] = handler
            info["mdhd"] = parse_mdhd(data, mdhd) if mdhd else None
            stbl = find_path(data, mdia, ["minf", "stbl"])
            if stbl is not None:
                stts = find_box(data, stbl, "stts")
                if stts is not None:
                    info["stts"] = parse_stts(data, stts)
                ctts = find_box(data, stbl, "ctts")
                info["has_ctts"] = ctts is not None
                stsz = find_box(data, stbl, "stsz")
                if stsz is not None:
                    info["stsz_sample_count"] = struct.unpack_from(
                        ">I", data, stsz.payload + 8
                    )[0]
                stsd = find_box(data, stbl, "stsd")
                if stsd is not None:
                    entries = []
                    entry_count = struct.unpack_from(">I", data, stsd.payload + 4)[0]
                    for entry in iter_boxes(data, stsd.payload + 8, stsd.end, limit=8):
                        e = {"format": entry.type, "size": entry.size}
                        if entry.type in ("avc1", "avc3"):
                            w, h = struct.unpack_from(">HH", data, entry.start + 32)
                            e["width"] = w
                            e["height"] = h
                            child = entry.start + 86  # VisualSampleEntry fixed part
                            for sub in iter_boxes(data, child, entry.end):
                                if sub.type == "avcC":
                                    e["avcC"] = parse_avcc(data, sub)
                                    break
                        elif entry.type == "mp4a":
                            channels = struct.unpack_from(">H", data, entry.start + 24)[0]
                            sample_rate = struct.unpack_from(">I", data, entry.start + 32)[0] >> 16
                            e["channels"] = channels
                            e["sample_rate"] = sample_rate
                            esds = None
                            child = entry.start + 36  # AudioSampleEntry fixed part
                            for sub in iter_boxes(data, child, entry.end):
                                if sub.type == "esds":
                                    esds = sub
                                    break
                            if esds is not None:
                                try:
                                    e["esds"] = parse_esds(data, esds)
                                except Exception as exc:  # noqa: BLE001
                                    e["esds_error"] = str(exc)
                        entries.append(e)
                    info["stsd_entry_count"] = entry_count
                    info["stsd"] = entries
        tracks.append(info)
    out["tracks"] = tracks
    return out


def summarize_original(parsed: dict) -> dict:
    video = next(t for t in parsed["tracks"] if t.get("handler") == "vide")
    audio = next(t for t in parsed["tracks"] if t.get("handler") == "soun")
    avc = next(e for e in video["stsd"] if e["format"] in ("avc1", "avc3"))
    mp4a = next(e for e in audio["stsd"] if e["format"] == "mp4a")
    stts = video["stts"]
    delta = stts["deltas"][0] if len(stts["deltas"]) == 1 else None
    fps = (
        f"{video['mdhd']['timescale'] // delta}/{1}"
        if delta and video["mdhd"]["timescale"] % delta == 0
        else f"{video['mdhd']['timescale']}/{delta}"
    )
    if delta and video["mdhd"]["timescale"] % delta != 0:
        # Reduce fraction.
        import math

        g = math.gcd(video["mdhd"]["timescale"], delta)
        fps = f"{video['mdhd']['timescale'] // g}/{delta // g}"
    esds = mp4a.get("esds", {})
    movie_timescale = parsed["mvhd"]["timescale"]

    def edited_duration(track):
        edits = (track.get("elst") or {}).get("entries") or []
        if edits:
            return round(sum(e["segment_duration"] for e in edits) / movie_timescale, 6)
        return track["mdhd"]["duration_seconds"] if track.get("mdhd") else None

    video_edited = edited_duration(video)
    audio_edited = edited_duration(audio)
    return {
        "width": avc["width"],
        "height": avc["height"],
        "video_codec": "h264",
        "profile": avc["avcC"]["profile"],
        "level": avc["avcC"]["level_idc"],
        "pix_fmt": "yuv420p (inferred: 8-bit 4:2:0 avcC)",
        "fps": fps,
        "nb_frames": stts["sample_count"],
        "video_sample_deltas": stts["deltas"],
        "video_mdhd_duration_seconds": video["mdhd"]["duration_seconds"],
        "video_edited_duration_seconds": video_edited,
        "audio_mdhd_duration_seconds": audio["mdhd"]["duration_seconds"],
        "audio_edited_duration_seconds": audio_edited,
        "mvhd_duration_seconds": parsed["mvhd"]["duration_seconds"],
        "edit_lists": {
            "video": video.get("elst"),
            "audio": audio.get("elst"),
            "note": "elst segment_duration is in mvhd timescale (90000); ffprobe format/stream duration reports the edited duration 3648750/90000 = 40.541667 s while raw mvhd/audio mdhd span 40.576 s",
        },
        "duration": video_edited if video_edited is not None else parsed["mvhd"]["duration_seconds"],
        "faststart": parsed["faststart"],
        "moov_before_mdat": parsed["moov_before_mdat"],
        "top_level_boxes": parsed["top_level_boxes"],
        "ctts_present": video.get("has_ctts", False),
        "audio_codec": "aac",
        "audio_profile": (esds.get("audio_object_type_name") or "").replace("AAC-", ""),
        "audio_object_type": esds.get("audio_object_type"),
        "audio_sample_rate": mp4a["sample_rate"],
        "audio_channels": mp4a["channels"],
        "audio_duration": audio_edited if audio_edited is not None else audio["mdhd"]["duration_seconds"],
        "audio_mdhd_duration_seconds": audio["mdhd"]["duration_seconds"],
        "audio_nb_frames": audio["stts"]["sample_count"],
        "raw_tracks": parsed["tracks"],
    }


def compare_fields(actual: dict, expected: dict) -> dict:
    mismatches = []
    for key, want in expected.items():
        got = actual.get(key)
        if isinstance(want, float):
            ok = isinstance(got, (int, float)) and abs(float(got) - want) <= 1.0e-6
        else:
            ok = got == want
        if not ok:
            mismatches.append({"field": key, "expected": want, "actual": got})
    return mismatches


def manifest_logo_entry(manifest: dict, name: str):
    for v in manifest.get("videos", []):
        if v.get("filename", "").rsplit(".", 1)[0] == name:
            return v
    raise KeyError(f"{name} not found in manifest")


def recompute_pack_digest(manifest: dict) -> str:
    lines = []
    for v in sorted(manifest["videos"], key=lambda r: r["index"]):
        lines.append(
            "{}\t{}\t{}\t{}\t{}\n".format(
                v["index"],
                v["action"],
                v["input"]["sha256"],
                v["output"]["sha256"],
                v["output"]["bytes"],
            )
        )
    return hashlib.sha256("".join(lines).encode("ascii")).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--original-root", default=r"C:\dgps4-cache\original")
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[4]))
    ap.add_argument("--canonical-manifest", required=True)
    ap.add_argument("--prepared-movies-dir", default=None)
    ap.add_argument("--boot-summary", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    original_root = Path(args.original_root)
    inv = json.loads((repo / "analysis/video/video_inventory.json").read_text(encoding="utf-8"))
    boot_cfg = json.loads((repo / "data/config/boot_config.json").read_text(encoding="utf-8"))
    canonical = json.loads(Path(args.canonical_manifest).read_text(encoding="utf-8"))
    stale = json.loads((repo / "analysis/video/prepared_movies_manifest.json").read_text(encoding="utf-8"))

    pak = original_root / "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    ucas = original_root / "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"
    utoc = original_root / "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"
    result: dict = {
        "schema": "dgps4.fix09.logo-parity-agent45/1",
        "inputs": {
            "original_root": str(original_root),
            "pak": {"path": str(pak), "bytes": pak.stat().st_size, "sha256": sha256_file(pak)},
            "ucas": {"bytes": ucas.stat().st_size, "sha256": sha256_file(ucas)},
            "utoc": {"bytes": utoc.stat().st_size, "sha256": sha256_file(utoc)},
            "video_inventory_sha256": sha256_file(repo / "analysis/video/video_inventory.json"),
            "boot_config_sha256": sha256_file(repo / "data/config/boot_config.json"),
            "canonical_manifest": {
                "path": str(Path(args.canonical_manifest).resolve()),
                "bytes": Path(args.canonical_manifest).stat().st_size,
                "sha256": sha256_file(Path(args.canonical_manifest)),
            },
            "stale_manifest": {
                "path": str((repo / "analysis/video/prepared_movies_manifest.json").resolve()),
                "bytes": (repo / "analysis/video/prepared_movies_manifest.json").stat().st_size,
                "sha256": sha256_file(repo / "analysis/video/prepared_movies_manifest.json"),
            },
        },
        "original_logos": {},
        "inventory_crosscheck": {},
        "boot_config_crosscheck": {},
        "canonical_manifest": {},
        "stale_manifest": {},
        "prepared_payloads": {},
        "timing": {},
        "budget": {},
        "verdicts": {},
    }

    inv_by_name = {m["name"]: m for m in inv["movies"]}
    canonical_sha = result["inputs"]["canonical_manifest"]["sha256"]

    # 1. Original logo slices from the original pak.
    with pak.open("rb") as handle:
        for variant, name in LOGO_NAMES.items():
            record = inv_by_name[name]
            expected_bytes, expected_sha = EXPECTED_ORIGINAL_BYTES[variant]
            handle.seek(int(record["data_offset"]))
            data = handle.read(int(record["data_size"]))
            got_sha = sha256_bytes(data)
            parsed = parse_mp4(data)
            summary = summarize_original(parsed)
            mismatches = compare_fields(summary, EXPECTED_ORIGINAL)
            # pix_fmt is derived from the original inventory (ffprobe) not avcC;
            # do not treat the inferred placeholder string as authoritative.
            mismatches = [m for m in mismatches if m["field"] != "pix_fmt"]
            inv_video = record.get("video", {})
            inv_audio = record.get("audio", {})
            inv_mismatches = []
            for field, want, got in [
                ("sha256", got_sha, record.get("sha256")),
                ("bytes", len(data), record.get("data_size")),
                ("width", summary["width"], inv_video.get("width")),
                ("height", summary["height"], inv_video.get("height")),
                ("profile", summary["profile"], inv_video.get("profile")),
                ("level", summary["level"], inv_video.get("level")),
                ("fps", summary["fps"], inv_video.get("r_frame_rate")),
                ("nb_frames", summary["nb_frames"], inv_video.get("nb_frames")),
                ("duration", summary["duration"], inv_video.get("duration_seconds")),
                ("audio_profile", summary["audio_profile"], (inv_audio.get("profile") or "").replace("AAC-", "")),
                ("audio_sample_rate", summary["audio_sample_rate"], inv_audio.get("sample_rate_hz")),
                ("audio_channels", summary["audio_channels"], inv_audio.get("channels")),
                ("audio_duration", summary["audio_duration"], inv_audio.get("duration_seconds")),
            ]:
                if isinstance(want, float) or isinstance(got, float):
                    ok = isinstance(want, (int, float)) and isinstance(got, (int, float)) and abs(float(want) - float(got)) <= 1.0e-6
                else:
                    ok = want == got
                if not ok:
                    inv_mismatches.append({"field": field, "parsed": want, "inventory": got})
            result["original_logos"][variant] = {
                "name": name,
                "relative_path": record["relative_path"],
                "pak_data_offset": record["data_offset"],
                "pak_data_size": record["data_size"],
                "sha256_from_pak": got_sha,
                "sha256_expected": expected_sha,
                "bytes_expected": expected_bytes,
                "pak_slice_sha_ok": got_sha == expected_sha and len(data) == expected_bytes,
                "parsed": {k: v for k, v in summary.items() if k != "raw_tracks"},
                "parsed_vs_expected_mismatches": mismatches,
                "parsed_vs_inventory_mismatches": inv_mismatches,
                "raw_tracks": summary["raw_tracks"],
            }
            result["inventory_crosscheck"][variant] = {
                "inventory_sha256": record.get("sha256"),
                "inventory_bytes": record.get("data_size"),
                "matches_pak_slice": record.get("sha256") == got_sha,
            }

    # 2. boot_config cross-check.
    logo_movies = boot_cfg.get("logo_movies", {})
    logo_media = boot_cfg.get("logo_media", {})
    media_movies = logo_media.get("movies", {})
    bc = {
        "logo_movies": logo_movies,
        "movie_duration_seconds": logo_media.get("movie_duration_seconds"),
        "timing_logo_fallback_duration_seconds": boot_cfg.get("timing_seconds", {}).get(
            "logo_fallback_duration_seconds"
        ),
        "variants": {},
    }
    for variant, name in LOGO_NAMES.items():
        orig = result["original_logos"][variant]
        rec = media_movies.get(variant, {})
        exp_uri = "Movie/" + orig["relative_path"]
        exp_video = (
            f"{EXPECTED_ORIGINAL['width']}x{EXPECTED_ORIGINAL['height']} "
            f"H.264 {EXPECTED_ORIGINAL['profile']}@L{EXPECTED_ORIGINAL['level'] / 10:.1f} "
            f"24fps {EXPECTED_ORIGINAL['nb_frames']} frames yuv420p"
        )
        exp_audio = "AAC-LC 48000 Hz stereo"
        checks = {
            "logo_movies_uri_matches_relative_path": logo_movies.get(variant) == exp_uri,
            "boot_config_sha256_matches_original": rec.get("sha256") == orig["sha256_from_pak"],
            "boot_config_bytes_match_original": rec.get("bytes") == orig["pak_data_size"],
            "boot_config_relative_path_matches": rec.get("relative_path") == orig["relative_path"],
            "boot_config_video_spec_matches_original": rec.get("video") == exp_video,
            "boot_config_audio_spec_matches_original": rec.get("audio") == exp_audio,
            "movie_duration_matches_original": abs(
                float(logo_media.get("movie_duration_seconds", 0.0)) - EXPECTED_ORIGINAL["duration"]
            )
            <= 1.0e-6,
        }
        bc["variants"][variant] = {
            "uri": logo_movies.get(variant),
            "declared": rec,
            "expected_video": exp_video,
            "expected_audio": exp_audio,
            "checks": checks,
            "ok": all(checks.values()),
        }
    result["boot_config_crosscheck"] = bc

    # 3. Canonical prepared manifest (uniform720 370f53cf).
    canonical_summary = canonical.get("summary", {})
    pack_digest = recompute_pack_digest(canonical)
    cm: dict = {
        "sha256": canonical_sha,
        "bytes": result["inputs"]["canonical_manifest"]["bytes"],
        "sha256_is_pinned_canonical": canonical_sha == CANONICAL_MANIFEST_SHA256,
        "policy": canonical.get("policy"),
        "generated_utc": canonical.get("generated_utc"),
        "summary": {
            k: canonical_summary.get(k)
            for k in (
                "inputs",
                "outputs",
                "passed",
                "failed",
                "actions",
                "input_bytes",
                "output_bytes",
                "output_resolutions",
                "output_video_profiles",
                "pack_digest_sha256",
                "wall_seconds",
            )
        },
        "pack_digest_recomputed": pack_digest,
        "pack_digest_matches_summary": pack_digest == canonical_summary.get("pack_digest_sha256"),
        "logos": {},
        "nondeterministic_fields": {},
    }
    canonical_ok = True
    for variant, name in LOGO_NAMES.items():
        entry = manifest_logo_entry(canonical, name)
        inp = entry["input"]
        out = entry["output"]
        orig = result["original_logos"][variant]
        input_expected = {
            "bytes": orig["pak_data_size"],
            "sha256": orig["sha256_from_pak"],
            "width": 1920,
            "height": 1080,
            "video_codec": "h264",
            "profile": "High",
            "level": 42,
            "pix_fmt": "yuv420p",
            "fps": "24/1",
            "nb_frames": 973,
            "duration": 40.541667,
            "faststart": True,
            "has_audio": True,
            "audio_codec": "aac",
            "audio_profile": "LC",
            "audio_sample_rate": 48000,
            "audio_channels": 2,
            "audio_duration": 40.541667,
        }
        input_mismatches = compare_fields(inp, input_expected)
        timing_checks = {
            "fps_preserved": out.get("fps") == inp.get("fps"),
            "nb_frames_preserved": out.get("nb_frames") == inp.get("nb_frames"),
            "duration_preserved": abs(float(out.get("duration", 0.0)) - float(inp.get("duration", 0.0))) <= 1.0e-6,
            "audio_duration_preserved": abs(float(out.get("audio_duration", 0.0)) - float(inp.get("audio_duration", 0.0))) <= 1.0e-6,
            "audio_profile_preserved": out.get("audio_profile") == inp.get("audio_profile"),
            "audio_sample_rate_preserved": out.get("audio_sample_rate") == inp.get("audio_sample_rate"),
            "audio_channels_preserved": out.get("audio_channels") == inp.get("audio_channels"),
            "faststart_output": out.get("faststart") is True,
            "verify_ok": bool(entry.get("ok")),
        }
        fidelity = {
            "resolution": f"{inp.get('width')}x{inp.get('height')} -> {out.get('width')}x{out.get('height')}",
            "video_profile_level": f"{inp.get('profile')}@L{float(inp.get('level', 0)) / 10:.1f} -> {out.get('profile')}@L{float(out.get('level', 0)) / 10:.1f}",
            "bytes": f"{inp.get('bytes')} -> {out.get('bytes')}",
            "bytes_delta": int(out.get("bytes", 0)) - int(inp.get("bytes", 0)),
            "downscaled": (out.get("width"), out.get("height")) != (inp.get("width"), inp.get("height")),
            "sha256_changed": out.get("sha256") != inp.get("sha256"),
        }
        ok = (
            not input_mismatches
            and all(timing_checks.values())
            and entry.get("action") == "transcode"
            and entry.get("output_relpath") == f"movies/movie_{entry['index']:02d}.mp4"
            and entry.get("app0_path") == f"/app0/movies/movie_{entry['index']:02d}.mp4"
        )
        canonical_ok = canonical_ok and ok
        cm["logos"][variant] = {
            "index": entry.get("index"),
            "filename": entry.get("filename"),
            "action": entry.get("action"),
            "e04_action": entry.get("e04_action"),
            "output_relpath": entry.get("output_relpath"),
            "app0_path": entry.get("app0_path"),
            "input": {k: inp.get(k) for k in input_expected},
            "input_matches_original": not input_mismatches,
            "input_mismatches": input_mismatches,
            "output": {
                k: out.get(k)
                for k in (
                    "bytes",
                    "sha256",
                    "width",
                    "height",
                    "video_codec",
                    "profile",
                    "level",
                    "pix_fmt",
                    "fps",
                    "nb_frames",
                    "duration",
                    "faststart",
                    "has_ctts",
                    "audio_codec",
                    "audio_profile",
                    "audio_sample_rate",
                    "audio_channels",
                    "audio_duration",
                )
            },
            "timing_checks": timing_checks,
            "fidelity_delta": fidelity,
            "verify": entry.get("verify"),
            "ok_truthful": ok,
        }
    cm["all_logos_truthful"] = canonical_ok
    cm["nondeterministic_fields"] = {
        "generated_utc": canonical.get("generated_utc"),
        "wall_seconds": canonical_summary.get("wall_seconds"),
        "tools": canonical.get("tools"),
        "output_out_dir": canonical.get("output", {}).get("out_dir"),
        "note": (
            "generated_utc, summary.wall_seconds, tools python/ffmpeg versions, "
            "output.out_dir and file-system paths change every run; byte-identical "
            "regeneration of 370f53cf additionally depends on host encoder math "
            "(AAC differs by 1 byte for logos 68/69/70 on Server 2025 per par09 agent-54)."
        ),
    }
    result["canonical_manifest"] = cm

    # 4. Stale in-tree manifest (action 1df0c144) vs canonical.
    sm: dict = {
        "sha256": result["inputs"]["stale_manifest"]["sha256"],
        "bytes": result["inputs"]["stale_manifest"]["bytes"],
        "sha256_is_pinned_stale": result["inputs"]["stale_manifest"]["sha256"] == STALE_MANIFEST_SHA256,
        "policy": stale.get("policy"),
        "generated_utc": stale.get("generated_utc"),
        "logos": {},
        "diff_vs_canonical": {},
    }
    for variant, name in LOGO_NAMES.items():
        entry = manifest_logo_entry(stale, name)
        out = entry.get("output") or {}
        canon_entry = manifest_logo_entry(canonical, name)
        canon_out = canon_entry.get("output") or {}
        canon_logo = cm["logos"][variant]
        claims_copy_original = (
            entry.get("action") == "copy"
            and out.get("sha256") == result["original_logos"][variant]["sha256_from_pak"]
            and out.get("bytes") == result["original_logos"][variant]["pak_data_size"]
        )
        sm["logos"][variant] = {
            "index": entry.get("index"),
            "action": entry.get("action"),
            "e04_action": entry.get("e04_action"),
            "declared_output": {
                k: out.get(k)
                for k in ("bytes", "sha256", "width", "height", "profile", "level", "fps", "nb_frames", "duration")
            },
            "canonical_ship_output": {
                k: canon_out.get(k)
                for k in ("bytes", "sha256", "width", "height", "profile", "level", "fps", "nb_frames", "duration")
            },
            "claims_copy_of_original": claims_copy_original,
            "matches_canonical_shipped_payload": (
                out.get("sha256") == canon_out.get("sha256") and out.get("bytes") == canon_out.get("bytes")
            ),
            "mismatch_vs_canonical_payload": (
                out.get("sha256") != canon_out.get("sha256") or out.get("bytes") != canon_out.get("bytes")
            ),
        }
    stale_diff = []
    canon_by_index = {v["index"]: v for v in canonical["videos"]}
    for v in sorted(stale.get("videos", []), key=lambda r: r["index"]):
        c = canon_by_index.get(v["index"])
        if c is None:
            stale_diff.append({"index": v["index"], "reason": "missing in canonical"})
            continue
        reasons = []
        if v.get("action") != c.get("action"):
            reasons.append(f"action {v.get('action')} != {c.get('action')}")
        so, co = v.get("output") or {}, c.get("output") or {}
        for key in ("sha256", "bytes", "width", "height", "profile", "level"):
            if so.get(key) != co.get(key):
                reasons.append(f"output.{key} {so.get(key)} != {co.get(key)}")
        if reasons:
            stale_diff.append(
                {
                    "index": v["index"],
                    "filename": v.get("filename"),
                    "reasons": reasons,
                }
            )
    sm["diff_vs_canonical"] = {
        "count": len(stale_diff),
        "entries": stale_diff,
        "stale_actions": stale.get("summary", {}).get("actions"),
        "canonical_actions": canonical.get("summary", {}).get("actions"),
        "stale_output_bytes": stale.get("summary", {}).get("output_bytes"),
        "canonical_output_bytes": canonical.get("summary", {}).get("output_bytes"),
    }
    result["stale_manifest"] = sm

    # 5. Timing model + boot-slice summary.
    original_dur = EXPECTED_ORIGINAL["duration"]
    frames = EXPECTED_ORIGINAL["nb_frames"]
    fps_num, fps_den = (int(x) for x in EXPECTED_ORIGINAL["fps"].split("/"))
    timing = {
        "original_duration_seconds": original_dur,
        "original_frames": frames,
        "original_fps": EXPECTED_ORIGINAL["fps"],
        "frames_over_fps_seconds": round(frames * fps_den / fps_num, 6),
        "boot_config_duration_seconds": logo_media.get("movie_duration_seconds"),
        "canonical_outputs_preserve_duration_fps_frames": canonical_ok,
        "canonical_logo_indices": {k: cm["logos"][k]["index"] for k in LOGO_NAMES},
    }
    if args.boot_summary:
        bs = json.loads(Path(args.boot_summary).read_text(encoding="utf-8"))
        logo = bs.get("logo", {})
        trace_lines = []
        trace_path = Path(args.boot_summary).with_name("trace.txt")
        if trace_path.is_file():
            trace_lines = trace_path.read_text(encoding="utf-8", errors="replace").splitlines()
        play_tick = None
        finish_tick = None
        finish_elapsed = None
        finish_event = None
        # trace.txt row format: <seq>|<tick>|<event>|<phase>[|<detail>]
        for line in trace_lines:
            parts = line.split("|")
            if len(parts) >= 5 and parts[2] == "play_media" and parts[3] == "boot_logo":
                play_tick = int(parts[1])
            if len(parts) >= 5 and parts[3] == "boot_logo" and "elapsed=" in parts[4]:
                finish_tick = int(parts[1])
                finish_elapsed = float(parts[4].split("elapsed=", 1)[1])
                finish_event = parts[2]
        simulated = bs.get("simulated_seconds")
        tick_hz = round(bs.get("ticks", 0) / simulated, 6) if simulated else None
        timing["boot_slice"] = {
            "summary_sha256": sha256_file(Path(args.boot_summary)),
            "ok": bs.get("ok"),
            "reached_title": bs.get("reached_title"),
            "ticks": bs.get("ticks"),
            "simulated_seconds": simulated,
            "tick_rate_hz": tick_hz,
            "logo": logo,
            "trace_play_tick": play_tick,
            "trace_finish_tick": finish_tick,
            "trace_finish_event": finish_event,
            "trace_finish_elapsed_seconds": finish_elapsed,
            "duration_matches_original": abs(float(logo.get("duration_seconds", 0.0)) - original_dur) <= 1.0e-6,
            "elapsed_delta_seconds": round(finish_elapsed - original_dur, 6) if finish_elapsed is not None else None,
            "elapsed_delta_ticks": round((finish_elapsed - original_dur) * tick_hz, 3) if finish_elapsed is not None and tick_hz else None,
            "played": logo.get("played"),
            "finished": logo.get("finished"),
            "variant": logo.get("variant"),
            "uri": logo.get("uri"),
            "metadata_only_note": (
                "boot-slice ConvertedBootMediaPlayer verifies logo metadata from "
                "video_inventory.json + boot_config.json and advances a fixed-step timer; "
                "it does not read the prepared manifest or MP4 payload bytes "
                "(payload_present=false)."
            ),
        }
    result["timing"] = timing

    # 5b. Optional: parse the actual prepared payloads on disk (e.g. canonical
    # p93 extract) and compare bytes + ISO-BMFF boxes against canonical manifest.
    if args.prepared_movies_dir:
        pmd = Path(args.prepared_movies_dir)
        prepared: dict = {
            "dir": str(pmd.resolve()),
            "present": pmd.is_dir(),
            "logo_payloads": {},
            "all_85_payloads": {},
            "duplicate_layout": {},
        }
        if pmd.is_dir():
            # logos
            prep_ok = True
            for variant, name in LOGO_NAMES.items():
                entry = manifest_logo_entry(canonical, name)
                path = pmd / f"movie_{entry['index']:02d}.mp4"
                info: dict = {"path": str(path), "exists": path.is_file()}
                if path.is_file():
                    data = path.read_bytes()
                    sha = sha256_bytes(data)
                    parsed = parse_mp4(data)
                    summary = summarize_original(parsed)
                    out = entry["output"]
                    checks = {
                        "sha256_matches_canonical_manifest": sha == out["sha256"],
                        "bytes_matches_canonical_manifest": len(data) == out["bytes"],
                        "width_matches": summary["width"] == out["width"],
                        "height_matches": summary["height"] == out["height"],
                        "profile_matches": summary["profile"] == out["profile"],
                        "level_matches": summary["level"] == out["level"],
                        "fps_matches": summary["fps"] == out["fps"],
                        "nb_frames_matches": summary["nb_frames"] == out["nb_frames"],
                        "duration_matches": abs(summary["duration"] - float(out["duration"])) <= 1.0e-6,
                        "audio_profile_matches": summary["audio_profile"] == out["audio_profile"],
                        "audio_sample_rate_matches": summary["audio_sample_rate"] == out["audio_sample_rate"],
                        "audio_channels_matches": summary["audio_channels"] == out["audio_channels"],
                        "audio_duration_matches": abs(summary["audio_duration"] - float(out["audio_duration"])) <= 1.0e-6,
                        "faststart": summary["faststart"] is True,
                        "resampled_downscaled_vs_original": (
                            summary["width"] < EXPECTED_ORIGINAL["width"]
                            or summary["height"] < EXPECTED_ORIGINAL["height"]
                        ),
                        "original_timing_preserved": (
                            summary["fps"] == EXPECTED_ORIGINAL["fps"]
                            and summary["nb_frames"] == EXPECTED_ORIGINAL["nb_frames"]
                            and abs(summary["duration"] - EXPECTED_ORIGINAL["duration"]) <= 1.0e-6
                            and abs(summary["audio_duration"] - EXPECTED_ORIGINAL["audio_duration"]) <= 1.0e-6
                            and summary["audio_profile"] == "LC"
                            and summary["audio_sample_rate"] == 48000
                            and summary["audio_channels"] == 2
                            and summary["audio_nb_frames"] == EXPECTED_ORIGINAL["audio_nb_frames"]
                        ),
                    }
                    prep_ok = prep_ok and all(checks.values())
                    info.update(
                        {
                            "bytes": len(data),
                            "sha256": sha,
                            "parsed": {
                                k: summary[k]
                                for k in (
                                    "width",
                                    "height",
                                    "video_codec",
                                    "profile",
                                    "level",
                                    "fps",
                                    "nb_frames",
                                    "duration",
                                    "faststart",
                                    "ctts_present",
                                    "audio_codec",
                                    "audio_profile",
                                    "audio_sample_rate",
                                    "audio_channels",
                                    "audio_duration",
                                    "audio_nb_frames",
                                    "top_level_boxes",
                                )
                            },
                            "checks": checks,
                            "all_checks_ok": all(checks.values()),
                        }
                    )
                else:
                    prep_ok = False
                prepared["logo_payloads"][variant] = info
            prepared["all_logos_parsed_ok"] = prep_ok

            # Full 85-file scan of the directory containing movies/.
            root = pmd.parent if pmd.name in ("movies", "assets") else pmd
            # locate the canonical movies dir: prefer <pmd>/movies if pmd is root
            candidates = {
                "movies": pmd if pmd.name == "movies" else root / "movies",
                "assets/video": root / "assets" / "video",
            }
            for label, d in candidates.items():
                if not d.is_dir():
                    continue
                files = sorted(d.glob("movie_*.mp4"))
                ok = 0
                mismatches = []
                for v in canonical["videos"]:
                    p = d / f"movie_{v['index']:02d}.mp4"
                    if not p.is_file():
                        mismatches.append({"index": v["index"], "reason": "missing"})
                        continue
                    data_sha = sha256_file(p)
                    if data_sha == v["output"]["sha256"] and p.stat().st_size == v["output"]["bytes"]:
                        ok += 1
                    else:
                        mismatches.append(
                            {
                                "index": v["index"],
                                "sha256": data_sha,
                                "bytes": p.stat().st_size,
                            }
                        )
                prepared["all_85_payloads"][label] = {
                    "dir": str(d.resolve()),
                    "movie_file_count": len(files),
                    "match_canonical_manifest": ok,
                    "expected": len(canonical["videos"]),
                    "mismatches": mismatches,
                    "ok": ok == len(canonical["videos"]) and len(files) == len(canonical["videos"]),
                }
            # Duplicate manifests in the extracted uroot.
            manifest_hits = []
            for dirpath, _dirnames, filenames in os.walk(root):
                for fn in filenames:
                    if fn == "prepared_movies_manifest.json":
                        q = Path(dirpath) / fn
                        manifest_hits.append(
                            {
                                "relative_path": str(q.relative_to(root)).replace("\\", "/"),
                                "bytes": q.stat().st_size,
                                "sha256": sha256_file(q),
                                "equals_canonical_370f53cf": sha256_file(q) == CANONICAL_MANIFEST_SHA256,
                            }
                        )
            prepared["duplicate_layout"] = {
                "root": str(root.resolve()),
                "prepared_manifest_copies": manifest_hits,
                "prepared_manifest_copy_count": len(manifest_hits),
                "movies_and_assets_video_identical": None,
            }
            if "movies" in prepared["all_85_payloads"] and "assets/video" in prepared["all_85_payloads"]:
                prepared["duplicate_layout"]["movies_and_assets_video_identical"] = (
                    prepared["all_85_payloads"]["movies"]["match_canonical_manifest"]
                    == len(canonical["videos"])
                    and prepared["all_85_payloads"]["assets/video"]["match_canonical_manifest"]
                    == len(canonical["videos"])
                )
        result["prepared_payloads"] = prepared

    # 6. Budget impact of keeping 1080p originals for the 3 logos.
    orig_total = sum(b for b, _ in EXPECTED_ORIGINAL_BYTES.values())
    canon_logo_total = sum(cm["logos"][k]["output"]["bytes"] for k in LOGO_NAMES)
    bundle_total = 2543275823
    budget = 2684354560
    headroom = budget - bundle_total
    delta = orig_total - canon_logo_total
    result["budget"] = {
        "original_logo_bytes_total": orig_total,
        "canonical_720p_logo_bytes_total": canon_logo_total,
        "delta_1080p_copies_minus_720p": delta,
        "uniform720_bundle_total_bytes": bundle_total,
        "bundle_budget_bytes": budget,
        "uniform720_bundle_headroom_bytes": headroom,
        "bundle_total_with_1080p_logo_copies": bundle_total + delta,
        "exceeds_bundle_budget_by": max(0, bundle_total + delta - budget),
        "bundle_total_if_85_loose_videos_removed": bundle_total - 118386369,
        "bundle_headroom_if_loose_videos_removed_then_1080p_logos": (
            budget - (bundle_total - 118386369 + delta)
        ),
        "note": (
            "Replacing the three 720p logo transcodes with byte-identical 1080p "
            "originals adds 159,885,849 B. That exceeds the 2.5 GiB bundle budget "
            "by 18,807,112 B unless the 85 duplicate loose bundle videos "
            "(118,386,369 B) are dropped (single /app0/movies layout) or the logos "
            "are staged outside the bundle budget as package extras."
        ),
    }

    # 7. Verdicts.
    orig_ok = all(
        v["pak_slice_sha_ok"] and not v["parsed_vs_expected_mismatches"]
        for v in result["original_logos"].values()
    )
    inv_ok = all(v["matches_pak_slice"] and not result["original_logos"][k]["parsed_vs_inventory_mismatches"]
                 for k, v in result["inventory_crosscheck"].items())
    bc_ok = all(v["ok"] for v in bc["variants"].values())
    stale_logos_mismatch = all(v["mismatch_vs_canonical_payload"] for v in sm["logos"].values())
    result["verdicts"] = {
        "original_logos_verified_from_pak": orig_ok,
        "inventory_matches_parsed": inv_ok,
        "boot_config_matches_original": bc_ok,
        "canonical_manifest_sha_is_370f53cf": canonical_sha == CANONICAL_MANIFEST_SHA256,
        "canonical_manifest_pack_digest_ok": cm["pack_digest_matches_summary"],
        "canonical_logos_truthful_timing_preserved": canonical_ok,
        "canonical_logos_downscaled_1080p_to_720p": all(
            cm["logos"][k]["fidelity_delta"]["downscaled"] for k in LOGO_NAMES
        ),
        "stale_manifest_sha_is_1df0c144": result["inputs"]["stale_manifest"]["sha256"] == STALE_MANIFEST_SHA256,
        "stale_manifest_logos_claim_original_copy": all(
            v["claims_copy_of_original"] for v in sm["logos"].values()
        ),
        "stale_manifest_logos_mismatch_canonical_payload": stale_logos_mismatch,
        "stale_vs_canonical_diff_count": len(stale_diff),
        "stale_vs_canonical_diff_indices": [d["index"] for d in stale_diff],
    }
    if result["prepared_payloads"].get("present"):
        pp = result["prepared_payloads"]
        result["verdicts"]["prepared_logo_payloads_match_manifest_and_timing"] = bool(
            pp.get("all_logos_parsed_ok")
        )
        result["verdicts"]["prepared_85_payloads_match_canonical"] = all(
            v["ok"] for v in pp["all_85_payloads"].values()
        )
        result["verdicts"]["duplicate_manifest_copy_count"] = pp["duplicate_layout"].get(
            "prepared_manifest_copy_count"
        )
        result["verdicts"]["duplicate_movies_layout_present"] = bool(
            "assets/video" in pp["all_85_payloads"] and "movies" in pp["all_85_payloads"]
        )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    # Compact stdout summary.
    print("original logos:")
    for k, v in result["original_logos"].items():
        p = v["parsed"]
        print(
            f"  {k} {v['name']}: {v['pak_data_size']}B sha {v['sha256_from_pak'][:16]} "
            f"{p['width']}x{p['height']} {p['profile']}@L{p['level'] / 10:.1f} "
            f"{p['fps']} {p['nb_frames']}f {p['duration']}s audio {p['audio_profile']} "
            f"{p['audio_sample_rate']}Hz {p['audio_channels']}ch faststart={p['faststart']} "
            f"slice_ok={v['pak_slice_sha_ok']} mism={v['parsed_vs_expected_mismatches']}"
        )
    print(
        "boot_config variants ok:",
        {k: v["ok"] for k, v in bc["variants"].items()},
    )
    print(
        "canonical manifest:",
        result["inputs"]["canonical_manifest"]["sha256"],
        "pack_digest_match=",
        cm["pack_digest_matches_summary"],
    )
    for k in LOGO_NAMES:
        l = cm["logos"][k]
        print(
            f"  canon {k} idx={l['index']} {l['action']} -> {l['output']['width']}x{l['output']['height']} "
            f"{l['output']['profile']}@L{l['output']['level'] / 10:.1f} {l['output']['bytes']}B "
            f"{l['output']['sha256'][:16]} fps={l['output']['fps']} frames={l['output']['nb_frames']} "
            f"dur={l['output']['duration']} truthful={l['ok_truthful']}"
        )
    print(
        "stale manifest:",
        result["inputs"]["stale_manifest"]["sha256"],
        "logos claim originals=",
        result["verdicts"]["stale_manifest_logos_claim_original_copy"],
        "mismatch shipped payload=",
        result["verdicts"]["stale_manifest_logos_mismatch_canonical_payload"],
        "diff_vs_canonical=",
        len(stale_diff),
    )
    if args.prepared_movies_dir:
        pp = result["prepared_payloads"]
        if pp.get("present"):
            for k, v in pp["logo_payloads"].items():
                if v.get("exists"):
                    p = v["parsed"]
                    print(
                        f"  prepared {k} {v['sha256'][:16]} {v['bytes']}B -> "
                        f"{p['width']}x{p['height']} {p['profile']}@L{p['level'] / 10:.1f} "
                        f"{p['fps']} {p['nb_frames']}f {p['duration']}s audio {p['audio_profile']} "
                        f"{p['audio_sample_rate']}Hz {p['audio_channels']}ch "
                        f"ok={v['all_checks_ok']} checks_failed={[c for c, ok in v['checks'].items() if not ok]}"
                    )
            for label, v in pp["all_85_payloads"].items():
                print(
                    f"  prepared dir {label}: files={v['movie_file_count']} match_manifest={v['match_canonical_manifest']}/{v['expected']}"
                )
            print(
                "  manifests found:",
                [(m["relative_path"], m["sha256"][:16]) for m in pp["duplicate_layout"]["prepared_manifest_copies"]],
            )
    if args.boot_summary:
        t = timing["boot_slice"]
        print(
            f"boot-slice: ok={t['ok']} logo={t['variant']} {t['uri']} played={t['played']} "
            f"finished={t['finished']} dur={t['logo'].get('duration_seconds')} "
            f"finish_elapsed={t['trace_finish_elapsed_seconds']} delta={t['elapsed_delta_seconds']}s "
            f"({t['elapsed_delta_ticks']} ticks @ {t['tick_rate_hz']} Hz)"
        )
    print("verdicts:", json.dumps(result["verdicts"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
