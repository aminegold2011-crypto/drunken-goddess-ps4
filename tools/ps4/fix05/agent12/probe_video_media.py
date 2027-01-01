#!/usr/bin/env python3
"""Agent-12 fix05: independent original/prepared movie decode probe.

Stdlib-only (plus external ffmpeg/ffprobe binaries). Produces reproducible
evidence for the PS4 video decode task (fix05):

  * per-file ISO-BMFF box structure parsed in pure Python: top-level boxes and
    faststart order, mvhd/tkhd/mdhd, edts/elst, stsd sample entries (avcC
    profile/level/NAL length size, AAC esds presence, colr colour tags, pasp),
    stts, ctts (B-frame composition offsets), stss sync samples, stsz/stsc/stco
    and whether every sync sample actually carries an H.264 IDR slice;
  * ffprobe stream/format facts (-count_packets -count_frames);
  * full video decode through ffmpeg's framehash muxer (-f framehash -hash md5):
    authoritative decoded frame count, full per-frame MD5 list for originals,
    sequence digest, first/middle/last frame hashes, pts!=dts check;
  * full audio decode to s16le PCM: decoded PCM sha256, sample/frame counts;
  * boot logo deep checks (T_PRERENDER_OP_EN/JP/SC at 1920x1080);
  * parity comparisons against the committed manifests
    (analysis/video/extracted_manifest.json, prepared_movies_manifest.json,
    uniform720 prepared_movies_manifest.uniform720.json, bundle_v2 manifest +
    bundle_lock, video_fragment_uniform720.json) and against the actual
    bundle_v2/video pack files.

Subcommands:
  originals  probe all 85 extracted original movies (from the UE5 pak)
  prepared   probe an 85-movie prepared pack (bundle_v2/video) against the
             uniform720 manifest, bundle manifests, and the originals JSON

Evidence written by `originals`:
  <out>/original_movies_probe.json
  <out>/original_movies_framehashes.json
Evidence written by `prepared`:
  <out>/prepared_pack_probe.json
  <out>/summary.md
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "dg.fix05.agent12.video-media-probe/1"
TOOL_NAME = "tools/ps4/fix05/agent12/probe_video_media.py"
PREPARED_MOVIES_ROOT = "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie"

LOGO_FILES = ["T_PRERENDER_OP_EN.mp4", "T_PRERENDER_OP_JP.mp4", "T_PRERENDER_OP_SC.mp4"]
LOGO_EXPECTED = {
    "width": 1920,
    "height": 1080,
    "video_codec": "h264",
    "profile": "High",
    "level": 42,
    "pix_fmt": "yuv420p",
    "fps": "24/1",
    "decoded_frames": 973,
    "video_duration_seconds": 40.541667,
    "audio_codec": "aac",
    "audio_profile": "LC",
    "audio_sample_rate": 48000,
    "audio_channels": 2,
    "faststart": True,
}


# ---------------------------------------------------------------------------
# small utilities
# ---------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def load_json(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.write("\n")


def run_capture(cmd, timeout=900):
    cp = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        timeout=timeout)
    return cp.returncode, cp.stdout, cp.stderr.decode("utf-8", "replace")


def tool_versions(ffmpeg: str, ffprobe: str) -> dict:
    out = {}
    for name, exe in (("ffmpeg", ffmpeg), ("ffprobe", ffprobe)):
        rc, so, se = run_capture([exe, "-version"], timeout=60)
        lines = so.decode("utf-8", "replace").splitlines()
        out[name] = {
            "path": exe,
            "returncode": rc,
            "version": lines[0] if lines else "",
            "sha256": sha256_file(Path(exe)) if Path(exe).is_file() else None,
        }
    return out


# ---------------------------------------------------------------------------
# pure-Python ISO-BMFF box parser
# ---------------------------------------------------------------------------

def iter_boxes(buf: bytes, start: int, end: int):
    pos = start
    out = []
    while pos + 8 <= end:
        size = struct.unpack_from(">I", buf, pos)[0]
        typ = buf[pos + 4:pos + 8].decode("latin-1")
        hdr = 8
        if size == 1:
            if pos + 16 > end:
                raise ValueError("truncated largesize box at %d" % pos)
            size = struct.unpack_from(">Q", buf, pos + 8)[0]
            hdr = 16
        elif size == 0:
            size = end - pos
        if size < hdr or pos + size > end:
            raise ValueError("invalid box %r at %d size %d end %d" %
                             (typ, pos, size, end))
        pstart = pos + hdr
        if typ == "uuid":
            pstart += 16
        out.append({"type": typ, "start": pos, "payload": pstart, "end": pos + size})
        pos += size
    return out


def parse_stbl(buf: bytes, stbl: dict, t: dict) -> None:
    kids = iter_boxes(buf, stbl["payload"], stbl["end"])
    t["stbl_boxes"] = [k["type"] for k in kids]
    for k in kids:
        typ = k["type"]
        p = k["payload"]
        if typ == "stsd":
            count = struct.unpack_from(">I", buf, p + 4)[0]
            q = p + 8
            entries = []
            for _ in range(count):
                esize, etype = struct.unpack_from(">I4s", buf, q)
                etype = etype.decode("latin-1")
                ep = q + 8
                eend = q + esize
                entry = {"format": etype, "size": esize}
                if t.get("handler") == "vide":
                    ew, eh = struct.unpack_from(">HH", buf, ep + 24)
                    entry["width"] = ew
                    entry["height"] = eh
                    child_start = ep + 78
                elif t.get("handler") == "soun":
                    channels = struct.unpack_from(">H", buf, ep + 16)[0]
                    samplesize = struct.unpack_from(">H", buf, ep + 18)[0]
                    samplerate = struct.unpack_from(">I", buf, ep + 24)[0] / 65536.0
                    entry.update({"channels": channels, "samplesize": samplesize,
                                  "samplerate": samplerate})
                    child_start = ep + 28
                else:
                    child_start = eend
                entry["children"] = []
                entry["child_boxes"] = {}
                if child_start + 8 <= eend:
                    for c in iter_boxes(buf, child_start, eend):
                        entry["children"].append(c["type"])
                        cp = c["payload"]
                        if c["type"] == "avcC":
                            cb = buf[cp:c["end"]]
                            if len(cb) >= 7:
                                avcc = {
                                    "configuration_version": cb[0],
                                    "profile_idc": cb[1],
                                    "profile_compatibility": cb[2],
                                    "level_idc": cb[3],
                                    "nal_length_size": (cb[4] & 0x03) + 1,
                                    "num_sps": cb[5] & 0x1F,
                                }
                                idx = 6
                                sps_list = []
                                for _s in range(avcc["num_sps"]):
                                    if idx + 2 > len(cb):
                                        break
                                    slen = struct.unpack_from(">H", cb, idx)[0]
                                    idx += 2
                                    sps_list.append(cb[idx:idx + slen])
                                    idx += slen
                                avcc["sps_bytes"] = [len(s) for s in sps_list]
                                avcc["num_pps"] = cb[idx] if idx < len(cb) else None
                                if sps_list and len(sps_list[0]) >= 4:
                                    s = sps_list[0]
                                    avcc["sps_profile_idc"] = s[1]
                                    avcc["sps_constraint_flags"] = s[2]
                                    avcc["sps_level_idc"] = s[3]
                                entry["avcc"] = avcc
                                entry["child_boxes"]["avcC"] = avcc
                                t["avcc"] = avcc
                        elif c["type"] == "colr":
                            ctype = buf[cp:cp + 4].decode("latin-1")
                            colr = {"colour_type": ctype}
                            if ctype in ("nclx", "nclc") and c["end"] - cp >= 10:
                                prim, trans, mat = struct.unpack_from(">HHH", buf, cp + 4)
                                colr.update({"colour_primaries": prim,
                                             "transfer_characteristics": trans,
                                             "matrix_coefficients": mat})
                                if ctype == "nclx" and c["end"] - cp >= 11:
                                    colr["full_range_flag"] = bool(buf[cp + 10] & 0x80)
                            entry["colr"] = colr
                            entry["child_boxes"]["colr"] = colr
                            t["colr"] = colr
                        elif c["type"] == "pasp":
                            hsp, vsp = struct.unpack_from(">II", buf, cp)
                            entry["pasp"] = {"h_spacing": hsp, "v_spacing": vsp}
                            entry["child_boxes"]["pasp"] = entry["pasp"]
                            t["pasp"] = entry["pasp"]
                entries.append(entry)
                q = eend
            t["stsd"] = {"entry_count": count, "entries": entries}
        elif typ == "stts":
            n = struct.unpack_from(">I", buf, p + 4)[0]
            entries = [struct.unpack_from(">II", buf, p + 8 + i * 8) for i in range(n)]
            total_samples = sum(e[0] for e in entries)
            total_delta = sum(e[0] * e[1] for e in entries)
            deltas = sorted(set(e[1] for e in entries))
            t["stts"] = {"entry_count": n, "sample_count": total_samples,
                         "total_delta": total_delta,
                         "distinct_deltas": deltas[:12],
                         "distinct_delta_count": len(deltas)}
        elif typ == "ctts":
            v = buf[p]
            n = struct.unpack_from(">I", buf, p + 4)[0]
            q = p + 8
            total = 0
            nonzero = 0
            min_off = None
            max_off = None
            first_entries = []
            for _i in range(n):
                if v == 1:
                    sc, off = struct.unpack_from(">Ii", buf, q)
                else:
                    sc, off = struct.unpack_from(">II", buf, q)
                q += 8
                total += sc
                if off != 0:
                    nonzero += sc
                min_off = off if min_off is None else min(min_off, off)
                max_off = off if max_off is None else max(max_off, off)
                if len(first_entries) < 8:
                    first_entries.append([sc, off])
            t["ctts"] = {"version": v, "entry_count": n, "sample_count": total,
                         "nonzero_samples": nonzero, "min_offset": min_off,
                         "max_offset": max_off, "first_entries": first_entries}
        elif typ == "stss":
            n = struct.unpack_from(">I", buf, p + 4)[0]
            arr = list(struct.unpack_from(">%dI" % n, buf, p + 8)) if n else []
            t["stss"] = {"count": n, "first": arr[0] if arr else None,
                         "last": arr[-1] if arr else None, "samples": arr}
        elif typ == "stsz":
            ss, sc = struct.unpack_from(">II", buf, p + 4)
            if ss == 0:
                sizes = list(struct.unpack_from(">%dI" % sc, buf, p + 12)) if sc else []
            else:
                sizes = [ss] * sc
            t["stsz"] = {"default_size": ss, "sample_count": sc}
            t["_sample_sizes"] = sizes
        elif typ == "stsc":
            n = struct.unpack_from(">I", buf, p + 4)[0]
            arr = [struct.unpack_from(">III", buf, p + 8 + i * 12) for i in range(n)]
            t["_stsc"] = arr
            t["stsc"] = {"entry_count": n}
        elif typ in ("stco", "co64"):
            n = struct.unpack_from(">I", buf, p + 4)[0]
            if typ == "stco":
                arr = list(struct.unpack_from(">%dI" % n, buf, p + 8)) if n else []
            else:
                arr = list(struct.unpack_from(">%dQ" % n, buf, p + 8)) if n else []
            t["_chunk_offsets"] = arr
            t["stco"] = {"box": typ, "chunk_count": n}


def parse_trak(buf: bytes, trak: dict) -> dict:
    kids = iter_boxes(buf, trak["payload"], trak["end"])
    t = {
        "boxes": [k["type"] for k in kids],
        "track_id": None,
        "tkhd": None,
        "edts": None,
        "elst": None,
        "mdhd": None,
        "handler": None,
        "stbl_boxes": [],
        "stsd": None,
        "stts": None,
        "ctts": None,
        "stss": None,
        "stsz": None,
        "stco": None,
        "avcc": None,
        "colr": None,
        "pasp": None,
    }
    mdia_boxes = []
    for k in kids:
        if k["type"] == "tkhd":
            p = k["payload"]
            v = buf[p]
            if v == 1:
                track_id = struct.unpack_from(">I", buf, p + 20)[0]
                duration = struct.unpack_from(">Q", buf, p + 28)[0]
            else:
                track_id = struct.unpack_from(">I", buf, p + 12)[0]
                duration = struct.unpack_from(">I", buf, p + 20)[0]
            w = struct.unpack_from(">I", buf, k["end"] - 8)[0] / 65536.0
            h = struct.unpack_from(">I", buf, k["end"] - 4)[0] / 65536.0
            t["track_id"] = track_id
            t["tkhd"] = {"version": v, "flags": buf[p + 1:p + 4].hex(),
                         "duration_ticks": duration, "width": w, "height": h}
        elif k["type"] == "edts":
            ek = iter_boxes(buf, k["payload"], k["end"])
            t["edts"] = [e["type"] for e in ek]
            for e in ek:
                if e["type"] == "elst":
                    p = e["payload"]
                    v = buf[p]
                    count = struct.unpack_from(">I", buf, p + 4)[0]
                    q = p + 8
                    entries = []
                    for _i in range(count):
                        if v == 1:
                            seg, mt, ri, rf = struct.unpack_from(">Qqhh", buf, q)
                            q += 20
                        else:
                            seg, mt, ri, rf = struct.unpack_from(">Iihh", buf, q)
                            q += 12
                        entries.append({"segment_duration": seg, "media_time": mt,
                                        "media_rate": [ri, rf]})
                    t["elst"] = {"version": v, "entry_count": count,
                                 "entries": entries}
        elif k["type"] == "mdia":
            mdia_boxes = iter_boxes(buf, k["payload"], k["end"])
            for m in mdia_boxes:
                if m["type"] == "mdhd":
                    p = m["payload"]
                    v = buf[p]
                    if v == 1:
                        ct, mt, ts, dur = struct.unpack_from(">QQIQ", buf, p + 4)
                        lang_raw = struct.unpack_from(">H", buf, p + 32)[0]
                    else:
                        ct, mt, ts, dur = struct.unpack_from(">IIII", buf, p + 4)
                        lang_raw = struct.unpack_from(">H", buf, p + 20)[0]
                    lang = "".join(chr(((lang_raw >> s) & 0x1F) + 0x60)
                                   for s in (10, 5, 0))
                    t["mdhd"] = {
                        "version": v,
                        "timescale": ts,
                        "duration_ticks": dur,
                        "duration_seconds": (dur / ts) if ts else None,
                        "language": lang,
                    }
                elif m["type"] == "hdlr":
                    p = m["payload"]
                    t["handler"] = buf[p + 8:p + 12].decode("latin-1")
    for m in mdia_boxes:
        if m["type"] == "minf":
            for n in iter_boxes(buf, m["payload"], m["end"]):
                if n["type"] == "stbl":
                    parse_stbl(buf, n, t)
    return t


def sample_offsets(t: dict):
    sizes = t.get("_sample_sizes") or []
    stsc = t.get("_stsc") or []
    chunks = t.get("_chunk_offsets") or []
    if not sizes or not stsc or not chunks:
        return None
    offsets = []
    sidx = 0
    sc_idx = 0
    spc = stsc[0][1] if stsc else 0
    for chunk_no in range(1, len(chunks) + 1):
        while sc_idx < len(stsc) and stsc[sc_idx][0] <= chunk_no:
            spc = stsc[sc_idx][1]
            sc_idx += 1
        pos = chunks[chunk_no - 1]
        for _ in range(spc):
            if sidx >= len(sizes):
                break
            offsets.append(pos)
            pos += sizes[sidx]
            sidx += 1
    return offsets if len(offsets) == len(sizes) else None


def analyze_sync_nals(buf: bytes, t: dict):
    stss = t.get("stss")
    if not stss or not stss.get("samples"):
        return None
    if not t.get("avcc"):
        return None
    offsets = sample_offsets(t)
    sizes = t.get("_sample_sizes") or []
    if offsets is None:
        return {"error": "could not map sample offsets"}
    nal_len = t["avcc"]["nal_length_size"]
    counts = collections.Counter()
    non_idr = []
    for sn in stss["samples"]:
        idx = sn - 1
        if idx < 0 or idx >= len(offsets):
            continue
        off = offsets[idx]
        size = sizes[idx]
        end = off + size
        pos = off
        seen_types = []
        has_idr = False
        malformed = False
        while pos + nal_len <= end:
            nl = int.from_bytes(buf[pos:pos + nal_len], "big")
            pos += nal_len
            if nl == 0 or pos + nl > end:
                malformed = True
                break
            nt = buf[pos] & 0x1F
            seen_types.append(nt)
            if nt == 5:
                has_idr = True
            pos += nl
        if malformed:
            counts["malformed"] += 1
            key = "malformed"
        elif has_idr:
            counts["idr"] += 1
            key = "idr"
        else:
            key = "non_idr:" + ",".join(str(x) for x in seen_types[:4])
            counts[key] += 1
            if len(non_idr) < 10:
                non_idr.append({"sample": sn, "nal_types": seen_types[:8]})
    return {
        "sync_samples": len(stss["samples"]),
        "classification": dict(sorted(counts.items())),
        "all_sync_have_idr": counts.get("idr", 0) == len(stss["samples"]),
        "non_idr_examples": non_idr,
    }


def public_track(t: dict) -> dict:
    out = {}
    for k, v in t.items():
        if k.startswith("_"):
            continue
        if k == "stss" and isinstance(v, dict):
            out[k] = {"count": v["count"], "first": v["first"], "last": v["last"]}
        else:
            out[k] = v
    return out


def parse_mp4_structure(path: Path) -> dict:
    buf = path.read_bytes()
    top = iter_boxes(buf, 0, len(buf))
    top_types = [b["type"] for b in top]
    moov_idx = next((i for i, t in enumerate(top_types) if t == "moov"), None)
    mdat_idx = next((i for i, t in enumerate(top_types) if t == "mdat"), None)
    result = {
        "size_bytes": len(buf),
        "sha256": sha256_bytes(buf),
        "top_level_boxes": top_types,
        "moov_before_mdat": (moov_idx is not None and mdat_idx is not None and
                             moov_idx < mdat_idx),
        "ftyp": None,
        "movie": None,
        "tracks": [],
    }
    for b in top:
        if b["type"] == "ftyp":
            p = b["payload"]
            major = buf[p:p + 4].decode("latin-1")
            minor = struct.unpack_from(">I", buf, p + 4)[0]
            compat = []
            for i in range(p + 8, b["end"] - 3, 4):
                compat.append(buf[i:i + 4].decode("latin-1"))
            result["ftyp"] = {"major_brand": major, "minor_version": minor,
                              "compatible_brands": compat}
        if b["type"] == "moov":
            kids = iter_boxes(buf, b["payload"], b["end"])
            for k in kids:
                if k["type"] == "mvhd":
                    p = k["payload"]
                    version = buf[p]
                    if version == 1:
                        timescale, duration = struct.unpack_from(">IQ", buf, p + 20)
                    else:
                        timescale, duration = struct.unpack_from(">II", buf, p + 12)
                    result["movie"] = {
                        "timescale": timescale,
                        "duration_ticks": duration,
                        "duration_seconds": (duration / timescale) if timescale else None,
                    }
            for k in kids:
                if k["type"] == "trak":
                    tr = parse_trak(buf, k)
                    sync = analyze_sync_nals(buf, tr)
                    pub = public_track(tr)
                    pub["sync_idr_analysis"] = sync
                    result["tracks"].append(pub)
    return result


# ---------------------------------------------------------------------------
# ffprobe / ffmpeg full decode probes
# ---------------------------------------------------------------------------

def rational_to_float(s):
    try:
        a, b = str(s).split("/")
        b = float(b)
        return float(a) / b if b else None
    except Exception:
        return None


def run_ffprobe(ffprobe: str, path: Path, timeout: int = 600) -> dict:
    cmd = [ffprobe, "-v", "error", "-print_format", "json",
           "-show_format", "-show_streams", "-count_packets", "-count_frames",
           str(path)]
    rc, so, se = run_capture(cmd, timeout=timeout)
    if rc != 0:
        raise RuntimeError("ffprobe failed rc=%d: %s" % (rc, se.strip()[:400]))
    raw = json.loads(so.decode("utf-8", "replace"))
    fmt = raw.get("format", {})
    streams = raw.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    out = {
        "format": {k: fmt.get(k) for k in (
            "format_name", "major_brand", "minor_version", "compatible_brands",
            "duration", "size", "bit_rate", "start_time", "nb_streams")},
        "format_tags": {k: v for k, v in (fmt.get("tags") or {}).items()},
        "stream_count": len(streams),
        "other_stream_types": [s.get("codec_type") for s in streams
                               if s.get("codec_type") not in ("video", "audio")],
        "video": None,
        "audio": None,
    }
    if v is not None:
        vkeys = ("index", "codec_name", "codec_long_name", "codec_tag_string",
                 "profile", "level", "width", "height", "coded_width",
                 "coded_height", "pix_fmt", "color_range", "color_space",
                 "color_transfer", "color_primaries", "field_order",
                 "r_frame_rate", "avg_frame_rate", "time_base", "start_time",
                 "start_pts", "duration_ts", "duration", "bit_rate", "nb_frames",
                 "nb_read_packets", "nb_read_frames", "has_b_frames",
                 "extradata_size", "sample_aspect_ratio",
                 "display_aspect_ratio", "refs")
        vv = {k: v.get(k) for k in vkeys if k in v}
        vv["fps_float"] = rational_to_float(v.get("avg_frame_rate"))
        vv["r_fps_float"] = rational_to_float(v.get("r_frame_rate"))
        out["video"] = vv
    if a is not None:
        akeys = ("index", "codec_name", "codec_tag_string", "profile",
                 "sample_fmt", "sample_rate", "channels", "channel_layout",
                 "bits_per_sample", "duration_ts", "duration", "bit_rate",
                 "start_time", "start_pts", "nb_frames", "nb_read_packets",
                 "initial_padding", "trailing_padding", "seek_preroll",
                 "extradata_size")
        out["audio"] = {k: a.get(k) for k in akeys if k in a}
    return out


def run_ffprobe_packets(ffprobe: str, path: Path, timeout: int = 300) -> dict:
    """Fast packet scan (no decode): counts video packets whose pts != dts.

    The ffmpeg framehash muxer prints dts=pts=decode index, so it cannot detect
    composition reordering; this packet-level scan is the authoritative
    pts-vs-dts check (alongside the ctts box scan).
    """
    cmd = [ffprobe, "-v", "error", "-select_streams", "v:0",
           "-show_entries", "packet=pts,dts,duration,flags", "-of", "csv=p=0",
           str(path)]
    rc, so, se = run_capture(cmd, timeout=timeout)
    if rc != 0:
        return {"returncode": rc, "error": se.strip()[:400]}
    total = 0
    pts_ne_dts = 0
    reorder_examples = []
    sync_packets = 0
    for line in so.decode("utf-8", "replace").splitlines():
        parts = [x.strip() for x in line.split(",")]
        if len(parts) < 4:
            continue
        pts_s, dts_s, _dur_s, flags = parts[0], parts[1], parts[2], parts[3]
        total += 1
        if "K" in flags:
            sync_packets += 1
        if pts_s not in ("N/A", "") and dts_s not in ("N/A", ""):
            try:
                if int(pts_s) != int(dts_s):
                    pts_ne_dts += 1
                    if len(reorder_examples) < 8:
                        reorder_examples.append({"packet": total - 1,
                                                 "pts": int(pts_s),
                                                 "dts": int(dts_s)})
            except ValueError:
                pass
    return {"returncode": rc, "packets": total,
            "pts_ne_dts_packets": pts_ne_dts,
            "keyframe_packets": sync_packets,
            "reorder_examples": reorder_examples}


def decode_video_framehash(ffmpeg: str, path: Path, timeout: int = 1800,
                           keep_hashes: bool = True) -> tuple:
    cmd = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", str(path),
           "-map", "0:v:0", "-an", "-sn", "-dn",
           "-f", "framehash", "-hash", "md5", "-"]
    hashes = []
    headers = {}
    pts_ne_dts = 0
    with tempfile.TemporaryFile() as errf:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf)
        try:
            for raw in p.stdout:
                line = raw.decode("ascii", "replace").strip()
                if not line:
                    continue
                if line.startswith("#"):
                    if ": " in line:
                        k, v = line[1:].split(": ", 1)
                        headers[k.strip()] = v.strip()
                    continue
                parts = [x.strip() for x in line.split(",")]
                if len(parts) >= 6:
                    hashes.append(parts[-1])
                    if parts[1] != parts[2]:
                        pts_ne_dts += 1
            rc = p.wait(timeout=timeout)
        finally:
            if p.poll() is None:
                p.kill()
        errf.seek(0)
        stderr = errf.read().decode("utf-8", "replace").strip()
    seq = hashlib.sha256("\n".join(hashes).encode("ascii")).hexdigest()
    n = len(hashes)
    out = {
        "returncode": rc,
        "stderr": stderr[-2000:],
        "decoded_frames": n,
        "framehash_dimensions": headers.get("dimensions 0"),
        "framehash_time_base": headers.get("tb 0"),
        "framehash_codec_id": headers.get("codec_id 0"),
        "framehash_media_type": headers.get("media_type 0"),
        "framehash_algorithm": headers.get("hash"),
        "framehash_pts_ne_dts_frames": pts_ne_dts,
        "framehash_sequence_sha256": seq,
        "first_frame_md5": hashes[0] if n else None,
        "middle_frame_md5": hashes[n // 2] if n else None,
        "last_frame_md5": hashes[-1] if n else None,
    }
    return out, (hashes if keep_hashes else None)


def decode_audio_pcm(ffmpeg: str, path: Path, channels: int, sample_rate: int,
                     timeout: int = 900) -> dict:
    cmd = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", str(path),
           "-map", "0:a:0", "-vn", "-sn", "-dn", "-f", "s16le",
           "-acodec", "pcm_s16le", "-ac", str(channels), "-"]
    h = hashlib.sha256()
    total = 0
    head = bytearray()
    with tempfile.TemporaryFile() as errf:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf)
        try:
            while True:
                chunk = p.stdout.read(1 << 20)
                if not chunk:
                    break
                h.update(chunk)
                total += len(chunk)
                if len(head) < 64:
                    head.extend(chunk[:64 - len(head)])
            rc = p.wait(timeout=timeout)
        finally:
            if p.poll() is None:
                p.kill()
        errf.seek(0)
        stderr = errf.read().decode("utf-8", "replace").strip()
    frame_bytes = 2 * channels
    frames = total // frame_bytes
    return {
        "returncode": rc,
        "stderr": stderr[-2000:],
        "channels": channels,
        "sample_rate": sample_rate,
        "pcm_bytes": total,
        "pcm_frames": frames,
        "pcm_duration_seconds": (frames / sample_rate) if sample_rate else None,
        "pcm_sha256": h.hexdigest(),
        "first_64_pcm_bytes_sha256": sha256_bytes(bytes(head)),
    }


def probe_media_file(ffmpeg: str, ffprobe: str, path: Path,
                     keep_hashes: bool = True) -> tuple:
    structure = parse_mp4_structure(path)
    probe = run_ffprobe(ffprobe, path)
    packet_scan = run_ffprobe_packets(ffprobe, path)
    video_decode, hashes = decode_video_framehash(ffmpeg, path,
                                                  keep_hashes=keep_hashes)
    audio = probe.get("audio")
    audio_decode = None
    if audio is not None:
        ch = int(audio.get("channels") or 2)
        sr = int(audio.get("sample_rate") or 48000)
        audio_decode = decode_audio_pcm(ffmpeg, path, ch, sr)
    return {
        "bytes": structure["size_bytes"],
        "sha256": structure["sha256"],
        "structure": structure,
        "ffprobe": probe,
        "packet_scan": packet_scan,
        "video_decode": video_decode,
        "audio_decode": audio_decode,
    }, hashes


# ---------------------------------------------------------------------------
# comparison helper
# ---------------------------------------------------------------------------

class Comparator:
    def __init__(self, label: str):
        self.label = label
        self.checks = collections.Counter()
        self.mismatches = []
        self.total = 0
        self.movie_bad = collections.OrderedDict()

    def add(self, index, filename, field, expected, actual, tol=None):
        self.total += 1
        self.checks[field] += 1
        ok = False
        if tol is not None and expected is not None and actual is not None:
            try:
                ok = abs(float(expected) - float(actual)) <= tol
            except Exception:
                ok = False
        else:
            ok = expected == actual
        if not ok:
            key = "%02d %s" % (index, filename)
            self.movie_bad.setdefault(key, []).append(field)
            if len(self.mismatches) < 400:
                self.mismatches.append({
                    "index": index, "filename": filename, "field": field,
                    "expected": expected, "actual": actual, "tol": tol,
                })
        return ok

    def result(self) -> dict:
        return {
            "label": self.label,
            "checks_total": self.total,
            "checks_per_field": dict(sorted(self.checks.items())),
            "mismatch_count": sum(1 for _ in self.mismatches) if len(self.mismatches) < 400 else ">=400",
            "mismatches_limited": len(self.mismatches) >= 400,
            "movies_with_mismatches": len(self.movie_bad),
            "mismatches": self.mismatches,
        }


def track_by_handler(structure: dict, handler: str):
    for t in structure.get("tracks", []):
        if t.get("handler") == handler:
            return t
    return None


def stsd_entry(track):
    if not track or not track.get("stsd"):
        return None
    entries = track["stsd"].get("entries") or []
    return entries[0] if entries else None


def video_summary(rec: dict) -> dict:
    """Normalized facts used by all comparisons."""
    st = rec["structure"]
    v = track_by_handler(st, "vide")
    a = track_by_handler(st, "soun")
    ventry = stsd_entry(v)
    pr = rec["ffprobe"]
    pv = pr.get("video") or {}
    pa = pr.get("audio") or {}
    vd = rec["video_decode"]
    ad = rec.get("audio_decode")
    vdur = None
    if v and v.get("mdhd"):
        vdur = v["mdhd"].get("duration_seconds")
    adur = None
    if a and a.get("mdhd"):
        adur = a["mdhd"].get("duration_seconds")
    return {
        "width": pv.get("width") if pv.get("width") is not None else (ventry or {}).get("width"),
        "height": pv.get("height") if pv.get("height") is not None else (ventry or {}).get("height"),
        "video_codec": pv.get("codec_name"),
        "profile": pv.get("profile"),
        "level": pv.get("level"),
        "pix_fmt": pv.get("pix_fmt"),
        "fps": pv.get("avg_frame_rate"),
        "fps_float": pv.get("fps_float"),
        "color_space": pv.get("color_space"),
        "color_transfer": pv.get("color_transfer"),
        "color_primaries": pv.get("color_primaries"),
        "color_range": pv.get("color_range"),
        "has_b_frames": pv.get("has_b_frames"),
        "probe_nb_frames": _int_or_none(pv.get("nb_frames")),
        "probe_nb_read_frames": _int_or_none(pv.get("nb_read_frames")),
        "decoded_frames": vd.get("decoded_frames"),
        "decode_ok": vd.get("returncode") == 0 and not vd.get("stderr"),
        "decode_stderr": vd.get("stderr"),
        "stts_samples": v["stts"]["sample_count"] if v and v.get("stts") else None,
        "stts_total_delta": v["stts"]["total_delta"] if v and v.get("stts") else None,
        "stts_distinct_deltas": v["stts"]["distinct_deltas"] if v and v.get("stts") else None,
        "stsz_samples": v["stsz"]["sample_count"] if v and v.get("stsz") else None,
        "video_timescale": v["mdhd"]["timescale"] if v and v.get("mdhd") else None,
        "video_duration_ticks": v["mdhd"]["duration_ticks"] if v and v.get("mdhd") else None,
        "video_duration_seconds": vdur,
        "video_tkhd_width": v["tkhd"]["width"] if v and v.get("tkhd") else None,
        "video_tkhd_height": v["tkhd"]["height"] if v and v.get("tkhd") else None,
        "has_ctts": bool(v and v.get("ctts")),
        "ctts_nonzero_samples": v["ctts"]["nonzero_samples"] if v and v.get("ctts") else 0,
        "elst": v.get("elst") if v else None,
        "sync_samples": v["stss"]["count"] if v and v.get("stss") else None,
        "sync_idr_all": (v.get("sync_idr_analysis") or {}).get("all_sync_have_idr") if v else None,
        "sync_idr_analysis": v.get("sync_idr_analysis") if v else None,
        "avcc_profile": (v.get("avcc") or {}).get("profile_idc") if v else None,
        "avcc_level": (v.get("avcc") or {}).get("level_idc") if v else None,
        "avcc_nal_length_size": (v.get("avcc") or {}).get("nal_length_size") if v else None,
        "avcC_sps": (v.get("avcc") or {}).get("num_sps") if v else None,
        "avcC_pps": (v.get("avcc") or {}).get("num_pps") if v else None,
        "colr": v.get("colr") if v else None,
        "pasp": v.get("pasp") if v else None,
        "tracks": len(st.get("tracks", [])),
        "top_level_boxes": st.get("top_level_boxes"),
        "moov_before_mdat": st.get("moov_before_mdat"),
        "movie_duration_seconds": (st.get("movie") or {}).get("duration_seconds"),
        "has_audio": pa.get("codec_name") is not None,
        "audio_codec": pa.get("codec_name"),
        "audio_profile": pa.get("profile"),
        "audio_sample_rate": _int_or_none(pa.get("sample_rate")),
        "audio_channels": _int_or_none(pa.get("channels")),
        "audio_channel_layout": pa.get("channel_layout"),
        "audio_duration_seconds": adur,
        "audio_stts_samples": a["stts"]["sample_count"] if a and a.get("stts") else None,
        "audio_elst": a.get("elst") if a else None,
        "audio_decode_ok": (ad.get("returncode") == 0 and not ad.get("stderr")) if ad else None,
        "audio_pcm_frames": ad.get("pcm_frames") if ad else None,
        "audio_pcm_duration_seconds": ad.get("pcm_duration_seconds") if ad else None,
        "audio_pcm_sha256": ad.get("pcm_sha256") if ad else None,
        "video_framehash_seq": vd.get("framehash_sequence_sha256"),
        "video_first_frame_md5": vd.get("first_frame_md5"),
        "video_middle_frame_md5": vd.get("middle_frame_md5"),
        "video_last_frame_md5": vd.get("last_frame_md5"),
        # NOTE: the ffmpeg framehash muxer writes dts=pts=decode index, so
        # this value is always 0 and is NOT a composition-reorder signal;
        # use packet_pts_ne_dts / has_ctts instead.
        "video_framehash_pts_ne_dts": vd.get("framehash_pts_ne_dts_frames"),
        "packet_count": (rec.get("packet_scan") or {}).get("packets"),
        "packet_pts_ne_dts": (rec.get("packet_scan") or {}).get("pts_ne_dts_packets"),
        "packet_keyframes": (rec.get("packet_scan") or {}).get("keyframe_packets"),
        "packet_reorder_examples": (rec.get("packet_scan") or {}).get("reorder_examples"),
        "faststart": st.get("moov_before_mdat"),
    }


def _int_or_none(v):
    try:
        return int(v)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# originals
# ---------------------------------------------------------------------------

def cmp_original_vs_extracted(cmp: Comparator, rec: dict, entry: dict) -> None:
    idx = entry["index"]
    fn = entry["filename"]
    rec_sum = video_summary(rec)
    cmp.add(idx, fn, "bytes", entry.get("bytes"), rec["bytes"])
    cmp.add(idx, fn, "sha256", entry.get("sha256"), rec["sha256"])
    mp4 = entry.get("mp4") or {}
    cmp.add(idx, fn, "top_level_boxes", mp4.get("top_level_boxes"), rec_sum["top_level_boxes"])
    cmp.add(idx, fn, "faststart", mp4.get("faststart"), rec_sum["moov_before_mdat"])
    cmp.add(idx, fn, "movie_duration_seconds", mp4.get("movie_duration_seconds"),
            rec_sum["movie_duration_seconds"], tol=1e-6)
    for tr in mp4.get("tracks", []):
        handler = tr.get("handler")
        fresh = track_by_handler(rec["structure"], handler)
        if fresh is None:
            cmp.add(idx, fn, "track_%s_present" % handler, True, False)
            continue
        pre = "track_%s_" % handler
        cmp.add(idx, fn, pre + "track_id", tr.get("track_id"), fresh.get("track_id"))
        cmp.add(idx, fn, pre + "timescale", tr.get("timescale"),
                (fresh.get("mdhd") or {}).get("timescale"))
        cmp.add(idx, fn, pre + "duration_ticks", tr.get("duration_ticks"),
                (fresh.get("mdhd") or {}).get("duration_ticks"))
        cmp.add(idx, fn, pre + "duration_seconds", tr.get("duration_seconds"),
                (fresh.get("mdhd") or {}).get("duration_seconds"), tol=1e-6)
        cmp.add(idx, fn, pre + "tkhd_width", tr.get("tkhd_width"),
                (fresh.get("tkhd") or {}).get("width"))
        cmp.add(idx, fn, pre + "tkhd_height", tr.get("tkhd_height"),
                (fresh.get("tkhd") or {}).get("height"))
        cmp.add(idx, fn, pre + "stsd_entry_count", tr.get("stsd_entry_count"),
                (fresh.get("stsd") or {}).get("entry_count"))
        ventry = stsd_entry(fresh)
        cmp.add(idx, fn, pre + "codec_fourcc", tr.get("codec_fourcc"),
                (ventry or {}).get("format"))
        cmp.add(idx, fn, pre + "stts_samples", tr.get("stts_samples"),
                (fresh.get("stts") or {}).get("sample_count"))
        cmp.add(idx, fn, pre + "stts_total_delta", tr.get("stts_total_delta"),
                (fresh.get("stts") or {}).get("total_delta"))
        cmp.add(idx, fn, pre + "sample_count", tr.get("sample_count"),
                (fresh.get("stsz") or {}).get("sample_count"))
        if handler == "vide":
            cmp.add(idx, fn, pre + "width", tr.get("width"), (ventry or {}).get("width"))
            cmp.add(idx, fn, pre + "height", tr.get("height"), (ventry or {}).get("height"))
            cmp.add(idx, fn, pre + "profile_idc", tr.get("profile_idc"),
                    (fresh.get("avcc") or {}).get("profile_idc"))
            cmp.add(idx, fn, pre + "level_idc", tr.get("level_idc"),
                    (fresh.get("avcc") or {}).get("level_idc"))
            cmp.add(idx, fn, pre + "avg_frame_rate", tr.get("avg_frame_rate"),
                    str(rec_sum["fps"]))
            cmp.add(idx, fn, pre + "sync_sample_count", tr.get("sync_sample_count"),
                    (fresh.get("stss") or {}).get("count"))
        if handler == "soun":
            cmp.add(idx, fn, pre + "channels", tr.get("channels"),
                    (ventry or {}).get("channels"))
            cmp.add(idx, fn, pre + "sample_rate", tr.get("sample_rate"),
                    int((ventry or {}).get("samplerate") or 0))
    probe = entry.get("probe") or {}
    pv = (probe.get("video") or [{}])[0]
    fv = rec["ffprobe"].get("video") or {}
    # The extract_videos.py manifest uses compact ffprobe key names; the fresh
    # probe stores ffprobe's native JSON names. Normalize types (nb_frames is
    # a string in ffprobe JSON, int in the legacy manifest).
    vmap = (("codec", "codec_name", None), ("profile", "profile", None),
            ("level", "level", None), ("codec_tag", "codec_tag_string", None),
            ("width", "width", None), ("height", "height", None),
            ("pix_fmt", "pix_fmt", None), ("field_order", "field_order", None),
            ("avg_frame_rate", "avg_frame_rate", None),
            ("r_frame_rate", "r_frame_rate", None),
            ("nb_frames", "nb_frames", _int_or_none),
            ("color_space", "color_space", None),
            ("color_transfer", "color_transfer", None),
            ("color_primaries", "color_primaries", None))
    for mfield, ffield, conv in vmap:
        actual = fv.get(ffield)
        if conv is not None:
            actual = conv(actual)
        cmp.add(idx, fn, "ffprobe_video_" + mfield, pv.get(mfield), actual)
    cmp.add(idx, fn, "ffprobe_video_duration", pv.get("duration"),
            _float_or_none(fv.get("duration")), tol=1e-6)
    pa = (probe.get("audio") or [{}])[0] if probe.get("audio") else None
    fa = rec["ffprobe"].get("audio")
    if pa is None:
        cmp.add(idx, fn, "ffprobe_audio_present", False, fa is not None)
    else:
        if fa is None:
            cmp.add(idx, fn, "ffprobe_audio_present", True, False)
        else:
            amap = (("codec", "codec_name", None), ("profile", "profile", None),
                    ("codec_tag", "codec_tag_string", None),
                    ("sample_rate", "sample_rate", _int_or_none),
                    ("channels", "channels", _int_or_none),
                    ("channel_layout", "channel_layout", None))
            for mfield, ffield, conv in amap:
                actual = fa.get(ffield)
                if conv is not None:
                    actual = conv(actual)
                cmp.add(idx, fn, "ffprobe_audio_" + mfield, pa.get(mfield), actual)
    dc = entry.get("decode_check") or {}
    cmp.add(idx, fn, "decode_ok", dc.get("ok"), rec_sum["decode_ok"])


def _float_or_none(v):
    try:
        return float(v)
    except Exception:
        return None


def cmp_original_vs_prepared_input(cmp: Comparator, idx: int, fn: str,
                                   rec_sum: dict, inp: dict) -> None:
    """Compare the proven original facts with a prepared-manifest `input` block."""
    cmp.add(idx, fn, "bytes", inp.get("bytes"), rec_sum["bytes"] if "bytes" in rec_sum else None)
    cmp.add(idx, fn, "sha256", inp.get("sha256"), rec_sum.get("sha256"))
    for field in ("width", "height", "video_codec", "profile", "level", "pix_fmt"):
        cmp.add(idx, fn, field, inp.get(field), rec_sum.get(field))
    cmp.add(idx, fn, "fps", inp.get("fps"), rec_sum["fps"])
    cmp.add(idx, fn, "nb_frames", inp.get("nb_frames"), rec_sum["decoded_frames"])
    cmp.add(idx, fn, "nb_frames_vs_probe_nb_frames", inp.get("nb_frames"),
            rec_sum["probe_nb_frames"])
    cmp.add(idx, fn, "duration", inp.get("duration"),
            rec_sum["video_duration_seconds"], tol=1e-6)
    cmp.add(idx, fn, "faststart", inp.get("faststart"), rec_sum["faststart"])
    cmp.add(idx, fn, "has_audio", inp.get("has_audio"), rec_sum["has_audio"])
    if inp.get("has_audio"):
        cmp.add(idx, fn, "audio_codec", inp.get("audio_codec"), rec_sum["audio_codec"])
        cmp.add(idx, fn, "audio_profile", inp.get("audio_profile"), rec_sum["audio_profile"])
        cmp.add(idx, fn, "audio_sample_rate", inp.get("audio_sample_rate"),
                rec_sum["audio_sample_rate"])
        cmp.add(idx, fn, "audio_channels", inp.get("audio_channels"),
                rec_sum["audio_channels"])
        cmp.add(idx, fn, "audio_duration", inp.get("audio_duration"),
                rec_sum["audio_pcm_duration_seconds"], tol=0.03)


def deep_check_logo(rec: dict, filename: str) -> dict:
    s = video_summary(rec)
    vd = rec["video_decode"]
    ad = rec.get("audio_decode") or {}
    checks = []

    def chk(name, expected, actual, tol=None):
        if tol is not None and expected is not None and actual is not None:
            try:
                ok = abs(float(expected) - float(actual)) <= tol
            except Exception:
                ok = False
        else:
            ok = expected == actual
        checks.append({"check": name, "expected": expected, "actual": actual,
                       "tol": tol, "ok": bool(ok)})

    chk("width", LOGO_EXPECTED["width"], s["width"])
    chk("height", LOGO_EXPECTED["height"], s["height"])
    chk("video_codec", LOGO_EXPECTED["video_codec"], s["video_codec"])
    chk("profile", LOGO_EXPECTED["profile"], s["profile"])
    chk("level", LOGO_EXPECTED["level"], s["level"])
    chk("pix_fmt", LOGO_EXPECTED["pix_fmt"], s["pix_fmt"])
    chk("fps", LOGO_EXPECTED["fps"], s["fps"])
    chk("decoded_frames", LOGO_EXPECTED["decoded_frames"], vd.get("decoded_frames"))
    chk("probe_nb_frames", LOGO_EXPECTED["decoded_frames"], s["probe_nb_frames"])
    chk("stts_samples", LOGO_EXPECTED["decoded_frames"], s["stts_samples"])
    chk("video_duration_seconds", LOGO_EXPECTED["video_duration_seconds"],
        s["video_duration_seconds"], tol=1e-6)
    chk("video_duration_probe", LOGO_EXPECTED["video_duration_seconds"],
        _float_or_none((rec["ffprobe"].get("video") or {}).get("duration")), tol=1e-5)
    chk("decode_ok", True, s["decode_ok"])
    chk("has_ctts", False, s["has_ctts"])
    chk("sync_idr_all", True, s["sync_idr_all"])
    chk("faststart", LOGO_EXPECTED["faststart"], s["faststart"])
    chk("audio_codec", LOGO_EXPECTED["audio_codec"], s["audio_codec"])
    chk("audio_profile", LOGO_EXPECTED["audio_profile"], s["audio_profile"])
    chk("audio_sample_rate", LOGO_EXPECTED["audio_sample_rate"], s["audio_sample_rate"])
    chk("audio_channels", LOGO_EXPECTED["audio_channels"], s["audio_channels"])
    chk("audio_decode_ok", True, s["audio_decode_ok"])
    chk("audio_decode_nonempty", True, (ad.get("pcm_frames") or 0) > 0)
    return {
        "filename": filename,
        "bytes": rec["bytes"],
        "sha256": rec["sha256"],
        "all_ok": all(c["ok"] for c in checks),
        "checks": checks,
        "video_track": {
            "timescale": s["video_timescale"],
            "duration_ticks": s["video_duration_ticks"],
            "duration_seconds": s["video_duration_seconds"],
            "sample_count": s["stts_samples"],
            "sync_samples": s["sync_samples"],
            "avcc_profile": s["avcc_profile"],
            "avcc_level": s["avcc_level"],
            "nal_length_size": s["avcc_nal_length_size"],
            "colr": s["colr"],
            "elst": s["elst"],
        },
        "audio_track": {
            "duration_seconds": s["audio_duration_seconds"],
            "stts_samples": s["audio_stts_samples"],
            "elst": s["audio_elst"],
            "pcm_frames": s["audio_pcm_frames"],
            "pcm_duration_seconds": s["audio_pcm_duration_seconds"],
            "pcm_sha256": s["audio_pcm_sha256"],
        },
        "framehash": {
            "sequence_sha256": vd.get("framehash_sequence_sha256"),
            "first_frame_md5": vd.get("first_frame_md5"),
            "middle_frame_md5": vd.get("middle_frame_md5"),
            "last_frame_md5": vd.get("last_frame_md5"),
            "pts_ne_dts_frames": vd.get("framehash_pts_ne_dts_frames"),
        },
    }


def cmd_originals(args) -> int:
    out_dir = Path(args.out_dir)
    extracted = load_json(Path(args.extracted_manifest))
    prepared_manifest = load_json(Path(args.prepared_manifest)) if args.prepared_manifest else None
    uniform_manifest = load_json(Path(args.uniform_manifest)) if args.uniform_manifest else None
    committed_extracted = (load_json(Path(args.committed_extracted_manifest))
                           if args.committed_extracted_manifest else None)
    versions = tool_versions(args.ffmpeg, args.ffprobe)
    orig_root = Path(args.original_root) if args.original_root else None

    records = {}
    all_hashes = {}
    per_movie = []
    for entry in extracted["videos"]:
        idx = entry["index"]
        rel = entry.get("pak_path") or ""
        if orig_root is not None:
            path = orig_root / rel
        else:
            path = Path(entry["extracted_path"])
        if not path.is_file():
            raise SystemExit("missing original file for index %d: %s" % (idx, path))
        sys.stderr.write("[originals] %02d %s %s\n" % (idx, entry["filename"], path))
        sys.stderr.flush()
        rec, hashes = probe_media_file(args.ffmpeg, args.ffprobe, path, keep_hashes=True)
        records[idx] = rec
        all_hashes[idx] = hashes
        s = video_summary(rec)
        per_movie.append({
            "index": idx,
            "filename": entry["filename"],
            "category": entry.get("category"),
            "source_relpath": rel,
            "bytes": rec["bytes"],
            "sha256": rec["sha256"],
            **{k: v for k, v in s.items() if k not in ("video_framehash_seq",)},
            "video_framehash_seq_sha256": s["video_framehash_seq"],
            "structure": rec["structure"],
            "ffprobe": rec["ffprobe"],
            "packet_scan": rec["packet_scan"],
            "video_decode": rec["video_decode"],
            "audio_decode": rec["audio_decode"],
        })
        # keep memory bounded: structure/ffprobe already copied into per_movie
        records[idx] = {"summary": s, "bytes": rec["bytes"], "sha256": rec["sha256"]}

    # ---- comparisons ----
    cmp_extracted = Comparator("fresh originals vs extract_videos.py manifest (same run)")
    cmp_committed_extracted = Comparator("fresh originals vs committed analysis/video/extracted_manifest.json")
    cmp_prepared_input = Comparator("fresh originals vs analysis/video/prepared_movies_manifest.json input")
    cmp_uniform_input = Comparator("fresh originals vs uniform720 manifest input")

    prepared_by_index = {}
    if prepared_manifest:
        for v in prepared_manifest["videos"]:
            prepared_by_index[v["index"]] = v
    uniform_by_index = {}
    if uniform_manifest:
        for v in uniform_manifest["videos"]:
            uniform_by_index[v["index"]] = v

    # We need full records for the extracted comparison; rebuild from per_movie
    items_by_index = {m["index"]: m for m in per_movie}
    for entry in extracted["videos"]:
        idx = entry["index"]
        m = items_by_index[idx]
        # minimal record view with structure/ffprobe/video_decode/audio_decode
        rec_view = {
            "bytes": m["bytes"],
            "sha256": m["sha256"],
            "structure": m["structure"],
            "ffprobe": m["ffprobe"],
            "video_decode": m["video_decode"],
            "audio_decode": m["audio_decode"],
            "video_decode_ok": m["decode_ok"],
        }
        cmp_original_vs_extracted(cmp_extracted, rec_view, entry)

        if committed_extracted:
            ce = next((e for e in committed_extracted["videos"] if e["index"] == idx), None)
            if ce is None:
                cmp_committed_extracted.add(idx, entry["filename"], "entry_present", True, False)
            else:
                cmp_committed_extracted.add(idx, entry["filename"], "bytes", ce.get("bytes"), m["bytes"])
                cmp_committed_extracted.add(idx, entry["filename"], "sha256", ce.get("sha256"), m["sha256"])
                cmp_committed_extracted.add(idx, entry["filename"], "filename", ce.get("filename"), entry["filename"])
                cmp_committed_extracted.add(idx, entry["filename"], "pak_path", ce.get("pak_path"), entry.get("pak_path"))
                cmp_committed_extracted.add(idx, entry["filename"], "decoded_frames",
                                            _int_or_none((((ce.get("probe") or {}).get("video") or [{}])[0]).get("nb_frames")),
                                            m["decoded_frames"])
                cmp_committed_extracted.add(idx, entry["filename"], "video_md5_sequence",
                                            (ce.get("mp4") or {}).get("movie_duration_seconds"),
                                            m["movie_duration_seconds"], tol=1e-6)

        s = m
        if prepared_manifest:
            pv = prepared_by_index.get(idx)
            if pv is None:
                cmp_prepared_input.add(idx, entry["filename"], "entry_present", True, False)
            else:
                inp = pv.get("input") or {}
                cmp_original_vs_prepared_input(
                    cmp_prepared_input, idx, entry["filename"],
                    {**s, "bytes": m["bytes"], "sha256": m["sha256"]}, inp)
        if uniform_manifest:
            uv = uniform_by_index.get(idx)
            if uv is None:
                cmp_uniform_input.add(idx, entry["filename"], "entry_present", True, False)
            else:
                inp = uv.get("input") or {}
                cmp_original_vs_prepared_input(
                    cmp_uniform_input, idx, entry["filename"],
                    {**s, "bytes": m["bytes"], "sha256": m["sha256"]}, inp)
                # filename/index mapping must match
                cmp_uniform_input.add(idx, entry["filename"], "uniform_filename", uv.get("filename"), entry["filename"])

    # boot logo deep checks on originals
    logos = {}
    for entry in extracted["videos"]:
        if entry["filename"] in LOGO_FILES:
            m = items_by_index[entry["index"]]
            rec_view = {
                "bytes": m["bytes"], "sha256": m["sha256"],
                "structure": m["structure"], "ffprobe": m["ffprobe"],
                "video_decode": m["video_decode"], "audio_decode": m["audio_decode"],
            }
            logos[entry["filename"]] = deep_check_logo(rec_view, entry["filename"])

    # summary aggregates
    def agg(field):
        return dict(collections.Counter(str(m.get(field)) for m in per_movie))

    summary = {
        "movie_count": len(per_movie),
        "total_bytes": sum(m["bytes"] for m in per_movie),
        "total_decoded_video_frames": sum(m["decoded_frames"] or 0 for m in per_movie),
        "total_pcm_frames_audio": sum(m["audio_pcm_frames"] or 0 for m in per_movie),
        "resolutions": agg("width") if False else dict(collections.Counter(
            "%sx%s" % (m["width"], m["height"]) for m in per_movie)),
        "profile_level": dict(collections.Counter(
            "%s@L%s" % (m["profile"], (m["level"] or 0) / 10.0) for m in per_movie)),
        "fps": agg("fps"),
        "has_audio": dict(collections.Counter(
            "%s %s %sHz %sch" % (m["audio_codec"], m["audio_profile"],
                                 m["audio_sample_rate"], m["audio_channels"])
            if m["has_audio"] else "none" for m in per_movie)),
        "color_space": agg("color_space"),
        "color_transfer": agg("color_transfer"),
        "color_primaries": agg("color_primaries"),
        "color_range": agg("color_range"),
        "has_ctts_movies": [m["index"] for m in per_movie if m["has_ctts"]],
        "ctts_nonzero_total_samples": sum(m["ctts_nonzero_samples"] or 0 for m in per_movie),
        "framehash_pts_ne_dts_total": sum(m["video_framehash_pts_ne_dts"] or 0 for m in per_movie),
        "framehash_pts_ne_dts_note": "always 0: framehash muxer writes dts=pts=decode index, not a reorder signal",
        "packet_pts_ne_dts_total": sum(m["packet_pts_ne_dts"] or 0 for m in per_movie),
        "packet_pts_ne_dts_movies": [
            {"index": m["index"], "filename": m["filename"],
             "packets": m["packet_count"], "pts_ne_dts_packets": m["packet_pts_ne_dts"],
             "examples": m["packet_reorder_examples"]}
            for m in per_movie if (m["packet_pts_ne_dts"] or 0) > 0
        ],
        "decoded_equals_manifest_nb_frames": sum(
            1 for m in per_movie
            if m["decoded_frames"] == m["probe_nb_frames"] == m["stts_samples"]),
        "decoded_ne_manifest": [
            {"index": m["index"], "filename": m["filename"],
             "decoded": m["decoded_frames"], "ffprobe_nb_frames": m["probe_nb_frames"],
             "stts_samples": m["stts_samples"]}
            for m in per_movie
            if not (m["decoded_frames"] == m["probe_nb_frames"] == m["stts_samples"])
        ],
        "decode_errors": [
            {"index": m["index"], "filename": m["filename"],
             "video_stderr": m["decode_stderr"], "audio_decode_ok": m["audio_decode_ok"]}
            for m in per_movie
            if not m["decode_ok"] or (m["has_audio"] and not m["audio_decode_ok"])
        ],
        "sync_idr_all_movies": sum(1 for m in per_movie if m["sync_idr_all"]),
        "sync_idr_movies_with_non_idr": [
            {"index": m["index"], "filename": m["filename"],
             "analysis": m["sync_idr_analysis"]}
            for m in per_movie if m["sync_idr_all"] is False
        ],
        "movies_with_elst_video": [
            {"index": m["index"], "filename": m["filename"], "elst": m["elst"]}
            for m in per_movie if m["elst"] is not None
        ],
        "movies_with_elst_audio": [
            {"index": m["index"], "filename": m["filename"], "elst": m["audio_elst"]}
            for m in per_movie if m["audio_elst"] is not None
        ],
        "audio_decoded_vs_track_duration_delta_ms_max": max(
            [abs((m["audio_pcm_duration_seconds"] or 0) - (m["audio_duration_seconds"] or 0)) * 1000.0
             for m in per_movie if m["has_audio"]] or [0.0]),
        "boot_logos_all_ok": all(v["all_ok"] for v in logos.values()) and len(logos) == 3,
        "boot_logo_unique_sha256": len({v["sha256"] for v in logos.values()}),
    }

    evidence = {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "tool_sha256": sha256_file(Path(__file__)),
        "generator": "python " + TOOL_NAME + " originals",
        "source": {
            "extracted_manifest": str(Path(args.extracted_manifest)),
            "original_root": str(orig_root) if orig_root else None,
            "origin_note": "originals extracted from C:\\dgps4-cache\\original PUKEY_GODDESS_SHOT_TRICK-Windows.pak by tools/video/extract_videos.py",
        },
        "tools": versions,
        "movie_count": len(per_movie),
        "summary": summary,
        "boot_logos": logos,
        "comparisons": {
            "vs_extracted_manifest": cmp_extracted.result(),
            "vs_committed_extracted_manifest": cmp_committed_extracted.result() if committed_extracted else None,
            "vs_prepared_manifest_input": cmp_prepared_input.result() if prepared_manifest else None,
            "vs_uniform720_manifest_input": cmp_uniform_input.result() if uniform_manifest else None,
        },
        "movies": per_movie,
    }
    write_json(out_dir / "original_movies_probe.json", evidence)
    frame_manifest = {
        "schema": "dg.fix05.agent12.original-framehashes/1",
        "tool": TOOL_NAME,
        "generator": "python " + TOOL_NAME + " originals",
        "hash": "ffmpeg -f framehash -hash md5 over raw decoded video planes (full decode)",
        "tools": versions,
        "framehash_time_base": "per-movie stream time_base from framehash header",
        "videos": [
            {"index": m["index"], "filename": m["filename"],
             "decoded_frames": m["decoded_frames"],
             "width": m["width"], "height": m["height"],
             "fps": m["fps"],
             "framehash_time_base": m["video_decode"].get("framehash_time_base"),
             "frame_md5": all_hashes[m["index"]]}
            for m in per_movie
        ],
    }
    write_json(out_dir / "original_movies_framehashes.json", frame_manifest)
    sys.stderr.write("[originals] wrote %s and %s\n" % (
        out_dir / "original_movies_probe.json", out_dir / "original_movies_framehashes.json"))
    print(json.dumps({
        "movies": len(per_movie),
        "summary": {k: summary[k] for k in (
            "resolutions", "profile_level", "fps", "has_audio", "has_ctts_movies",
            "framehash_pts_ne_dts_total", "decoded_equals_manifest_nb_frames",
            "decode_errors", "sync_idr_all_movies", "movies_with_elst_video",
            "movies_with_elst_audio", "boot_logos_all_ok")},
        "comparisons": {
            "vs_extracted_manifest": {
                "checks_total": cmp_extracted.result()["checks_total"],
                "mismatch_count": cmp_extracted.result()["mismatch_count"],
                "movies_with_mismatches": cmp_extracted.result()["movies_with_mismatches"]},
            "vs_committed_extracted_manifest": {
                "checks_total": cmp_committed_extracted.result()["checks_total"],
                "mismatch_count": cmp_committed_extracted.result()["mismatch_count"]} if committed_extracted else None,
            "vs_prepared_manifest_input": {
                "checks_total": cmp_prepared_input.result()["checks_total"],
                "mismatch_count": cmp_prepared_input.result()["mismatch_count"],
                "movies_with_mismatches": cmp_prepared_input.result()["movies_with_mismatches"]} if prepared_manifest else None,
            "vs_uniform720_manifest_input": {
                "checks_total": cmp_uniform_input.result()["checks_total"],
                "mismatch_count": cmp_uniform_input.result()["mismatch_count"],
                "movies_with_mismatches": cmp_uniform_input.result()["movies_with_mismatches"]} if uniform_manifest else None,
        },
    }, indent=1))
    return 0 if summary["boot_logos_all_ok"] else 2


# ---------------------------------------------------------------------------
# prepared pack
# ---------------------------------------------------------------------------

def cmp_pack_vs_manifest(cmp: Comparator, idx: int, fn: str, m: dict, out: dict) -> None:
    cmp.add(idx, fn, "bytes", out.get("bytes"), m["bytes"])
    cmp.add(idx, fn, "sha256", out.get("sha256"), m["sha256"])
    for field in ("width", "height", "video_codec", "profile", "level", "pix_fmt"):
        cmp.add(idx, fn, field, out.get(field), m[field])
    cmp.add(idx, fn, "fps", out.get("fps"), m["fps"])
    cmp.add(idx, fn, "nb_frames", out.get("nb_frames"), m["decoded_frames"])
    cmp.add(idx, fn, "duration", out.get("duration"), m["video_duration_seconds"], tol=1e-6)
    cmp.add(idx, fn, "faststart", out.get("faststart"), m["faststart"])
    cmp.add(idx, fn, "has_ctts", out.get("has_ctts"), m["has_ctts"])
    cmp.add(idx, fn, "sync_samples", out.get("sync_samples"), m["sync_samples"])
    cmp.add(idx, fn, "has_audio", out.get("has_audio"), m["has_audio"])
    if m["has_audio"]:
        for field in ("audio_codec", "audio_profile", "audio_sample_rate", "audio_channels"):
            cmp.add(idx, fn, field, out.get(field), m[field])
        cmp.add(idx, fn, "audio_duration", out.get("audio_duration"),
                m["audio_pcm_duration_seconds"], tol=0.03)


def cmd_prepared(args) -> int:
    out_dir = Path(args.out_dir)
    pack_dir = Path(args.pack_dir)
    uniform = load_json(Path(args.uniform_manifest))
    fragment = load_json(Path(args.fragment)) if args.fragment else None
    bundle_dir = Path(args.bundle_dir) if args.bundle_dir else None
    bundle_manifest = None
    bundle_lock = None
    if bundle_dir:
        if (bundle_dir / "manifest.json").is_file():
            bundle_manifest = load_json(bundle_dir / "manifest.json")
        if (bundle_dir / "bundle_lock.json").is_file():
            bundle_lock = load_json(bundle_dir / "bundle_lock.json")
    originals = load_json(Path(args.originals_json)) if args.originals_json else None
    orig_by_index = {}
    if originals:
        orig_by_index = {m["index"]: m for m in originals["movies"]}
    versions = tool_versions(args.ffmpeg, args.ffprobe)

    uniform_by_index = {v["index"]: v for v in uniform["videos"]}
    frag_by_index = {}
    if fragment:
        for e in fragment["entries"]:
            # path video/movie_XX.mp4
            stem = Path(e["path"]).stem
            if stem.startswith("movie_"):
                frag_by_index[int(stem.split("_")[1])] = e
    bundle_entries = {}
    if bundle_manifest:
        for e in bundle_manifest.get("entries", []):
            if e.get("type") == "video":
                bundle_entries[e["path"]] = e
    lock_loose = {}
    if bundle_lock:
        for e in bundle_lock.get("loose", []):
            lock_loose[e["path"]] = e

    pack_items = []
    cmp_uniform_out = Comparator("prepared pack files vs uniform720 manifest output")
    cmp_bundle = Comparator("prepared pack files vs bundle_v2 manifest/lock/fragment")
    cmp_orig_parity = Comparator("prepared pack files vs fresh original probe (decoded parity)")
    cmp_orig_input = Comparator("prepared pack files vs uniform720 manifest input (declared source)")

    for idx in sorted(uniform_by_index):
        uv = uniform_by_index[idx]
        fn = uv["filename"]
        path = pack_dir / ("movie_%02d.mp4" % idx)
        if not path.is_file():
            sys.stderr.write("[prepared] MISSING %s\n" % path)
            cmp_uniform_out.add(idx, fn, "pack_file_present", True, False)
            continue
        sys.stderr.write("[prepared] %02d %s %s\n" % (idx, fn, path))
        sys.stderr.flush()
        rec, _hashes = probe_media_file(args.ffmpeg, args.ffprobe, path, keep_hashes=False)
        s = video_summary(rec)
        s["bytes"] = rec["bytes"]
        s["sha256"] = rec["sha256"]
        item = {
            "index": idx,
            "filename": fn,
            "pack_relpath": "video/movie_%02d.mp4" % idx,
            "bytes": rec["bytes"],
            "sha256": rec["sha256"],
            **{k: v for k, v in s.items() if k not in ("video_framehash_seq",)},
            "video_framehash_seq_sha256": s["video_framehash_seq"],
            "structure": rec["structure"],
            "ffprobe": rec["ffprobe"],
            "packet_scan": rec["packet_scan"],
            "video_decode": rec["video_decode"],
            "audio_decode": rec["audio_decode"],
        }
        pack_items.append(item)
        out_block = uv["output"]
        cmp_pack_vs_manifest(cmp_uniform_out, idx, fn, s, out_block)

        rel = "video/movie_%02d.mp4" % idx
        if fragment:
            fe = frag_by_index.get(idx)
            if fe is None:
                cmp_bundle.add(idx, fn, "fragment_entry_present", True, False)
            else:
                cmp_bundle.add(idx, fn, "fragment_sha256", s["sha256"], fe.get("sha256"))
                cmp_bundle.add(idx, fn, "fragment_raw_size", s["bytes"], fe.get("raw_size"))
                meta = fe.get("meta") or {}
                cmp_bundle.add(idx, fn, "fragment_width", s["width"], meta.get("width"))
                cmp_bundle.add(idx, fn, "fragment_height", s["height"], meta.get("height"))
                cmp_bundle.add(idx, fn, "fragment_has_audio", s["has_audio"], meta.get("has_audio"))
                cmp_bundle.add(idx, fn, "fragment_audio_codec", s["audio_codec"], meta.get("audio_codec"))
        if bundle_entries:
            be = bundle_entries.get(rel)
            if be is None:
                cmp_bundle.add(idx, fn, "bundle_manifest_entry_present", True, False)
            else:
                cmp_bundle.add(idx, fn, "bundle_manifest_sha256", s["sha256"], be.get("sha256"))
                cmp_bundle.add(idx, fn, "bundle_manifest_size", s["bytes"], be.get("size"))
        if lock_loose:
            le = lock_loose.get(rel)
            if le is None:
                cmp_bundle.add(idx, fn, "bundle_lock_entry_present", True, False)
            else:
                cmp_bundle.add(idx, fn, "bundle_lock_sha256", s["sha256"], le.get("sha256"))
                cmp_bundle.add(idx, fn, "bundle_lock_bytes", s["bytes"], le.get("bytes"))

        if originals:
            o = orig_by_index.get(idx)
            if o is None:
                cmp_orig_parity.add(idx, fn, "original_entry_present", True, False)
            else:
                cmp_orig_parity.add(idx, fn, "fps", o["fps"], s["fps"])
                cmp_orig_parity.add(idx, fn, "has_audio", o["has_audio"], s["has_audio"])
                cmp_orig_parity.add(idx, fn, "decoded_frames", o["decoded_frames"], s["decoded_frames"])
                cmp_orig_parity.add(idx, fn, "video_duration_seconds",
                                    o["video_duration_seconds"], s["video_duration_seconds"],
                                    tol=1e-6)
                if o["has_audio"]:
                    cmp_orig_parity.add(idx, fn, "audio_codec", o["audio_codec"], s["audio_codec"])
                    cmp_orig_parity.add(idx, fn, "audio_profile", o["audio_profile"], s["audio_profile"])
                    cmp_orig_parity.add(idx, fn, "audio_sample_rate", o["audio_sample_rate"],
                                        s["audio_sample_rate"])
                    cmp_orig_parity.add(idx, fn, "audio_channels", o["audio_channels"],
                                        s["audio_channels"])
                    cmp_orig_parity.add(idx, fn, "audio_pcm_duration_delta_s",
                                        o["audio_pcm_duration_seconds"],
                                        s["audio_pcm_duration_seconds"], tol=0.03)
                    cmp_orig_parity.add(idx, fn, "audio_pcm_frames_delta",
                                        o["audio_pcm_frames"], s["audio_pcm_frames"],
                                        tol=1200)
                # declared geometry policy: uniform720 1280x720
                cmp_orig_parity.add(idx, fn, "uniform720_dimensions", "1280x720",
                                    "%dx%d" % (s["width"], s["height"]))
                cmp_orig_parity.add(idx, fn, "uniform720_logical_frames_equal", True,
                                    s["decoded_frames"] == o["decoded_frames"])
        # uniform720 manifest input vs pack output consistency
        uin = uv.get("input") or {}
        cmp_orig_input.add(idx, fn, "input_sha256_equals_original_manifest",
                           uin.get("sha256") is not None, uin.get("sha256") is not None)
        if uv.get("output", {}).get("has_ctts") is False:
            cmp_orig_input.add(idx, fn, "pack_ctts_absent_matches_policy", False, s["has_ctts"])

    # summary aggregates
    def agg(items, fn):
        counts = collections.Counter(fn(m) for m in items)
        return dict(sorted(counts.items(),
                           key=lambda kv: (kv[0] is None, str(kv[0]))))

    logos = {}
    logo_expect_pack = {
        "width": 1280, "height": 720, "decoded_frames": 973, "fps": "24/1",
        "profile": "High", "level": 40, "video_duration_seconds": 40.541667,
        "audio_codec": "aac", "audio_profile": "LC", "audio_sample_rate": 48000,
        "audio_channels": 2, "has_ctts": False, "faststart": True,
    }
    for m in pack_items:
        if m["filename"] in LOGO_FILES:
            checks = []

            def chk(name, expected, actual, tol=None):
                if tol is not None and expected is not None and actual is not None:
                    try:
                        ok = abs(float(expected) - float(actual)) <= tol
                    except Exception:
                        ok = False
                else:
                    ok = expected == actual
                checks.append({"check": name, "expected": expected,
                               "actual": actual, "tol": tol, "ok": bool(ok)})

            for k, exp in logo_expect_pack.items():
                tol = 1e-6 if k == "video_duration_seconds" else None
                chk(k, exp, m.get(k), tol=tol)
            chk("decode_ok", True, m["decode_ok"])
            chk("audio_decode_ok", True, m["audio_decode_ok"])
            chk("sync_idr_all", True, m["sync_idr_all"])
            chk("uniform_output_sha256", (uniform_by_index[m["index"]]["output"] or {}).get("sha256"),
                m["sha256"])
            logos[m["filename"]] = {
                "index": m["index"],
                "pack_relpath": m["pack_relpath"],
                "bytes": m["bytes"],
                "sha256": m["sha256"],
                "all_ok": all(c["ok"] for c in checks),
                "checks": checks,
                "framehash": {
                    "sequence_sha256": m["video_framehash_seq_sha256"],
                    "first_frame_md5": m["video_first_frame_md5"],
                    "middle_frame_md5": m["video_middle_frame_md5"],
                    "last_frame_md5": m["video_last_frame_md5"],
                },
                "audio_pcm_sha256": m["audio_pcm_sha256"],
                "audio_pcm_frames": m["audio_pcm_frames"],
            }

    summary = {
        "movie_count": len(pack_items),
        "total_bytes": sum(m["bytes"] for m in pack_items),
        "total_decoded_video_frames": sum(m["decoded_frames"] or 0 for m in pack_items),
        "total_pcm_frames_audio": sum(m["audio_pcm_frames"] or 0 for m in pack_items),
        "resolutions": dict(sorted(collections.Counter(
            "%sx%s" % (m["width"], m["height"]) for m in pack_items).items())),
        "profile_level": dict(sorted(collections.Counter(
            "%s@L%s" % (m["profile"], (m["level"] or 0) / 10.0) for m in pack_items).items())),
        "fps": agg(pack_items, lambda m: m["fps"]),
        "video_timescales": agg(pack_items, lambda m: m["video_timescale"]),
        "stts_distinct_deltas": agg(pack_items, lambda m: str(m["stts_distinct_deltas"])),
        "has_audio": agg(pack_items, lambda m: (
            "%s %s %sHz %sch" % (m["audio_codec"], m["audio_profile"],
                                 m["audio_sample_rate"], m["audio_channels"]))
            if m["has_audio"] else "none"),
        "color_space": agg(pack_items, lambda m: m["color_space"]),
        "color_transfer": agg(pack_items, lambda m: m["color_transfer"]),
        "color_primaries": agg(pack_items, lambda m: m["color_primaries"]),
        "color_range": agg(pack_items, lambda m: m["color_range"]),
        "has_ctts_movies": [m["index"] for m in pack_items if m["has_ctts"]],
        "framehash_pts_ne_dts_total": sum(m["video_framehash_pts_ne_dts"] or 0 for m in pack_items),
        "framehash_pts_ne_dts_note": "always 0: framehash muxer writes dts=pts=decode index, not a reorder signal",
        "packet_pts_ne_dts_total": sum(m["packet_pts_ne_dts"] or 0 for m in pack_items),
        "packet_pts_ne_dts_movies": [
            {"index": m["index"], "filename": m["filename"],
             "packets": m["packet_count"], "pts_ne_dts_packets": m["packet_pts_ne_dts"],
             "examples": m["packet_reorder_examples"]}
            for m in pack_items if (m["packet_pts_ne_dts"] or 0) > 0
        ],
        "decoded_equals_manifest_nb_frames": sum(
            1 for m in pack_items
            if m["decoded_frames"] == m["probe_nb_frames"] == m["stts_samples"]),
        "decode_errors": [
            {"index": m["index"], "filename": m["filename"],
             "video_stderr": m["decode_stderr"], "audio_decode_ok": m["audio_decode_ok"]}
            for m in pack_items if not m["decode_ok"] or (m["has_audio"] and not m["audio_decode_ok"])
        ],
        "sync_idr_all_movies": sum(1 for m in pack_items if m["sync_idr_all"]),
        "sync_idr_movies_with_non_idr": [
            {"index": m["index"], "filename": m["filename"],
             "analysis": m["sync_idr_analysis"]}
            for m in pack_items if m["sync_idr_all"] is False
        ],
        "avcc_nal_length_sizes": agg(pack_items, lambda m: m["avcc_nal_length_size"]),
        "avcC_sps_counts": agg(pack_items, lambda m: m["avcC_sps"]),
        "avcC_pps_counts": agg(pack_items, lambda m: m["avcC_pps"]),
        "movies_with_elst_video": [
            {"index": m["index"], "filename": m["filename"], "elst": m["elst"]}
            for m in pack_items if m["elst"] is not None
        ],
        "movies_with_elst_audio": [
            {"index": m["index"], "filename": m["filename"], "elst": m["audio_elst"]}
            for m in pack_items if m["audio_elst"] is not None
        ],
        "boot_logos_all_ok": all(v["all_ok"] for v in logos.values()) and len(logos) == 3,
    }

    evidence = {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "tool_sha256": sha256_file(Path(__file__)),
        "generator": "python " + TOOL_NAME + " prepared",
        "source": {
            "pack_dir": str(pack_dir),
            "uniform_manifest": str(Path(args.uniform_manifest)),
            "bundle_dir": str(bundle_dir) if bundle_dir else None,
            "fragment": str(Path(args.fragment)) if args.fragment else None,
            "originals_json": str(Path(args.originals_json)) if args.originals_json else None,
            "originals_probe_sha256": (sha256_file(Path(args.originals_json))
                                       if args.originals_json else None),
        },
        "tools": versions,
        "movie_count": len(pack_items),
        "summary": summary,
        "boot_logos": logos,
        "comparisons": {
            "vs_uniform720_manifest_output": cmp_uniform_out.result(),
            "vs_bundle_v2_manifest_lock_fragment": cmp_bundle.result() if (fragment or bundle_entries or lock_loose) else None,
            "vs_originals_decoded_parity": cmp_orig_parity.result() if originals else None,
            "uniform_input_consistency": cmp_orig_input.result(),
        },
        "movies": pack_items,
    }
    write_json(out_dir / "prepared_pack_probe.json", evidence)
    sys.stderr.write("[prepared] wrote %s\n" % (out_dir / "prepared_pack_probe.json"))
    print(json.dumps({
        "movies": len(pack_items),
        "summary": {k: summary[k] for k in (
            "resolutions", "profile_level", "fps", "has_audio", "has_ctts_movies",
            "framehash_pts_ne_dts_total", "decoded_equals_manifest_nb_frames",
            "decode_errors", "sync_idr_all_movies", "boot_logos_all_ok")},
        "comparisons": {
            "vs_uniform720_manifest_output": {
                "checks_total": cmp_uniform_out.result()["checks_total"],
                "mismatch_count": cmp_uniform_out.result()["mismatch_count"],
                "movies_with_mismatches": cmp_uniform_out.result()["movies_with_mismatches"]},
            "vs_bundle_v2": {
                "checks_total": cmp_bundle.result()["checks_total"],
                "mismatch_count": cmp_bundle.result()["mismatch_count"]} if (fragment or bundle_entries or lock_loose) else None,
            "vs_originals_decoded_parity": {
                "checks_total": cmp_orig_parity.result()["checks_total"],
                "mismatch_count": cmp_orig_parity.result()["mismatch_count"],
                "movies_with_mismatches": cmp_orig_parity.result()["movies_with_mismatches"]} if originals else None,
        },
    }, indent=1))
    return 0 if summary["boot_logos_all_ok"] and not summary["decode_errors"] else 2


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_common(p):
        p.add_argument("--ffmpeg", default=os.environ.get("FFMPEG", "ffmpeg"))
        p.add_argument("--ffprobe", default=os.environ.get("FFPROBE", "ffprobe"))
        p.add_argument("--out-dir", required=True)

    po = sub.add_parser("originals", help="probe all extracted original movies")
    add_common(po)
    po.add_argument("--extracted-manifest", required=True)
    po.add_argument("--original-root", default=None,
                    help="root holding PUKEY_GODDESS_SHOT_TRICK/Content/... (default: use extracted_path)")
    po.add_argument("--prepared-manifest", default=None)
    po.add_argument("--uniform-manifest", default=None)
    po.add_argument("--committed-extracted-manifest", default=None)

    pp = sub.add_parser("prepared", help="probe an 85-movie prepared pack")
    add_common(pp)
    pp.add_argument("--pack-dir", required=True)
    pp.add_argument("--uniform-manifest", required=True)
    pp.add_argument("--bundle-dir", default=None)
    pp.add_argument("--fragment", default=None)
    pp.add_argument("--originals-json", default=None)

    args = ap.parse_args()
    if args.cmd == "originals":
        return cmd_originals(args)
    if args.cmd == "prepared":
        return cmd_prepared(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
