#!/usr/bin/env python3
"""fix09 agent-58 independent verifier: prepared_movies_manifest.json truthfulness.

Checks (stdlib only, no ffprobe):
  A. Manifest file bytes/sha256/CRLF layout and schema.
  B. Every videos[i].input sha256/bytes vs the original MP4 extracted from the
     original UE5 pak (C:/dgps4-cache/analysis/video/<source_relpath>).
  C. Every videos[i].output sha256/bytes vs the prepared payload
     (<prepared_dir>/movies/movie_XX.mp4).
  D. Pure-Python ISO-BMFF parse of every input and output MP4 compared with
     the manifest metadata (width/height/profile/level/fps/frames/duration/
     faststart/ctts/audio).
  E. Summary totals, actions, resolutions, profiles, checks, pack_digest.

Usage:
  python verify_manifest_payloads.py --repo-root WT --originals DIR \
      --prepared DIR --out result.json
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import os
import struct
import sys
from fractions import Fraction
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def boxes(data: bytes, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        size = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8].decode("latin1")
        hdr = 8
        if size == 1:
            if pos + 16 > end:
                break
            size = struct.unpack(">Q", data[pos + 8:pos + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - pos
        if size < hdr or pos + size > end:
            break
        yield typ, pos, hdr, size
        pos += size


def find_children(data: bytes, start: int, end: int, typ: str):
    return [(p, h, s) for t, p, h, s in boxes(data, start, end) if t == typ]


def parse_hdlr(data, p, h, s):
    body = p + h
    handler = data[body + 8:body + 12].decode("latin1", "replace")
    return handler


def parse_mvhd(data, p, h, s):
    body = p + h
    version = data[body]
    if version == 1:
        timescale, duration = struct.unpack(">IQ", data[body + 20:body + 32])
    else:
        timescale, duration = struct.unpack(">II", data[body + 12:body + 20])
    return timescale, duration


def parse_tkhd_id(data, p, h, s):
    body = p + h
    version = data[body]
    off = body + (20 if version == 1 else 12)
    return struct.unpack(">I", data[off:off + 4])[0]


def parse_mdhd(data, p, h, s):
    body = p + h
    version = data[body]
    if version == 1:
        timescale, duration = struct.unpack(">IQ", data[body + 20:body + 32])
    else:
        timescale, duration = struct.unpack(">II", data[body + 12:body + 20])
    return timescale, duration


def parse_elst(data, p, h, s):
    body = p + h
    version = data[body]
    count = struct.unpack(">I", data[body + 4:body + 8])[0]
    pos = body + 8
    segs = []
    for _ in range(count):
        if version == 1:
            seg_dur, media_time = struct.unpack(">Qq", data[pos:pos + 16])
            pos += 16 + 4
        else:
            seg_dur, media_time = struct.unpack(">Ii", data[pos:pos + 8])
            pos += 8 + 4
        segs.append((seg_dur, media_time))
    return segs


def parse_stts(data, p, h, s):
    body = p + h
    count = struct.unpack(">I", data[body + 4:body + 8])[0]
    pos = body + 8
    entries = []
    for _ in range(count):
        sc, sd = struct.unpack(">II", data[pos:pos + 8])
        entries.append((sc, sd))
        pos += 8
    return entries


def parse_stss(data, p, h, s):
    body = p + h
    return struct.unpack(">I", data[body + 4:body + 8])[0]


def parse_stsd(data, p, h, s, handler):
    body = p + h
    count = struct.unpack(">I", data[body + 4:body + 8])[0]
    pos = body + 8
    out = {"entry_count": count}
    if count < 1:
        return out
    esize, etyp = struct.unpack(">I4s", data[pos:pos + 8])
    etyp = etyp.decode("latin1")
    out["format"] = etyp
    if handler == "vide":
        w, ht = struct.unpack(">HH", data[pos + 32:pos + 36])
        out["width"] = w
        out["height"] = ht
        child_start = pos + 86
        for t, cp, ch, cs in boxes(data, child_start, pos + esize):
            if t == "avcC":
                cb = cp + ch
                out["avc_profile_idc"] = data[cb + 1]
                out["avc_level_idc"] = data[cb + 3]
                out["avcC"] = data[cb:cb + min(cs - ch, 8)].hex()
    elif handler == "soun":
        channels = struct.unpack(">H", data[pos + 24:pos + 26])[0]
        samplerate = struct.unpack(">I", data[pos + 32:pos + 36])[0] >> 16
        out["channels"] = channels
        out["sample_rate"] = samplerate
        child_start = pos + 36
        for t, cp, ch, cs in boxes(data, child_start, pos + esize):
            if t == "esds":
                cb = cp + ch
                # skip version/flags (4), then descriptor tag 0x03 (ES_Descr)
                q = cb + 4
                if data[q] == 0x03:
                    q += 1
                    # size is variable-length 1..4 bytes
                    for _ in range(4):
                        b = data[q]
                        q += 1
                        if not (b & 0x80):
                            break
                    # ES_ID(2), flags(1)
                    flags = data[q + 2]
                    q += 3
                    if flags & 0x80:
                        q += 2
                    if flags & 0x40:
                        q += 1 + data[q]
                    if flags & 0x20:
                        q += 2
                if data[q] == 0x04:
                    q += 1
                    for _ in range(4):
                        b = data[q]
                        q += 1
                        if not (b & 0x80):
                            break
                    out["object_type_indication"] = data[q]
                    q += 1  # objectTypeIndication
                    q += 1  # streamType/upStream/reserved
                    q += 3  # bufferSizeDB
                    q += 4  # maxBitrate
                    q += 4  # avgBitrate
                if data[q] == 0x05:
                    q += 1
                    for _ in range(4):
                        b = data[q]
                        q += 1
                        if not (b & 0x80):
                            break
                    asc = data[q:q + 2]
                    out["asc"] = asc.hex()
                    bits = int.from_bytes(asc, "big")
                    aot = (bits >> (16 - 5)) & 0x1F
                    sfi = (bits >> (16 - 9)) & 0x0F
                    chc = (bits >> (16 - 13)) & 0x0F
                    out["aac_object_type"] = aot
                    out["asc_sfi"] = sfi
                    out["asc_channels"] = chc
    return out


def parse_mp4(path: Path):
    data = path.read_bytes()
    top = [(t, p, h, s) for t, p, h, s in boxes(data, 0, len(data))]
    top_types = [t for t, _, _, _ in top]
    moov = next(((p, h, s) for t, p, h, s in top if t == "moov"), None)
    if moov is None:
        raise ValueError("no moov box")
    mdat_idx = next((i for i, (t, _, _, _) in enumerate(top) if t == "mdat"), None)
    moov_idx = next((i for i, (t, _, _, _) in enumerate(top) if t == "moov"), None)
    faststart = moov_idx is not None and mdat_idx is not None and moov_idx < mdat_idx
    mp, mh, ms = moov
    info = {
        "top_level_boxes": top_types,
        "faststart": faststart,
        "size": len(data),
        "tracks": {},
    }
    mv = find_children(data, mp + mh, mp + ms, "mvhd")
    mvhd_ts, mvhd_dur = parse_mvhd(data, *mv[0]) if mv else (0, 0)
    info["mvhd_timescale"] = mvhd_ts
    info["mvhd_duration"] = mvhd_dur
    for ctp, ch, cs in find_children(data, mp + mh, mp + ms, "trak"):
        cbody = ctp + ch
        cend = cbody + cs - 8  # trak size includes header at ctp
        cend = ctp + cs
        tk = find_children(data, cbody, cend, "tkhd")
        tid = parse_tkhd_id(data, *tk[0]) if tk else 0
        mdia = find_children(data, cbody, cend, "mdia")
        if not mdia:
            continue
        dp, dh, ds = mdia[0]
        dbody = dp + dh
        dend = dp + ds
        hd = find_children(data, dbody, dend, "hdlr")
        handler = parse_hdlr(data, *hd[0]) if hd else ""
        md = find_children(data, dbody, dend, "mdhd")
        mdhd_ts, mdhd_dur = parse_mdhd(data, *md[0]) if md else (0, 0)
        el = find_children(data, cbody, cend, "edts")
        elst = []
        if el:
            ep, eh, es = el[0]
            e = find_children(data, ep + eh, ep + es, "elst")
            if e:
                elst = parse_elst(data, *e[0])
        minf = find_children(data, dbody, dend, "minf")
        stbl = find_children(data, minf[0][0] + minf[0][1], minf[0][0] + minf[0][2], "stbl") if minf else []
        tr = {
            "track_id": tid,
            "handler": handler,
            "timescale": mdhd_ts,
            "mdhd_duration": mdhd_dur / mdhd_ts if mdhd_ts else 0.0,
            "elst": elst,
        }
        if elst and mvhd_ts:
            seg = sum(sd for sd, mt in elst if mt != -1) or sum(sd for sd, _ in elst)
            tr["edited_duration"] = seg / mvhd_ts
        else:
            tr["edited_duration"] = tr["mdhd_duration"]
        if stbl:
            sp, sh, ss = stbl[0]
            sb = sp + sh
            se = sp + ss

            def one(t):
                r = find_children(data, sb, se, t)
                return r[0] if r else None

            r = one("stsd")
            if r:
                tr["stsd"] = parse_stsd(data, *r, handler)
            r = one("stts")
            if r:
                entries = parse_stts(data, *r)
                total = sum(c for c, _ in entries)
                dur_units = sum(c * d for c, d in entries)
                tr["nb_frames"] = total
                tr["stts_duration"] = dur_units / mdhd_ts if mdhd_ts else 0.0
                if entries and len(set(d for _, d in entries)) == 1 and entries[0][1] > 0:
                    fr = Fraction(mdhd_ts, entries[0][1])
                    tr["fps"] = f"{fr.numerator}/{fr.denominator}"
                elif dur_units > 0:
                    fr = Fraction(total * mdhd_ts, dur_units).limit_denominator(100000)
                    tr["fps"] = f"{fr.numerator}/{fr.denominator}"
            r = one("ctts")
            tr["has_ctts"] = r is not None
            r = one("stss")
            if r:
                tr["sync_samples"] = parse_stss(data, *r)
        info["tracks"][handler] = tr
    return info


PROFILE_NAMES = {66: "Baseline", 77: "Main", 88: "Extended", 100: "High", 110: "High10", 122: "High422", 244: "High444"}
SFI_RATES = {0: 96000, 1: 88200, 2: 64000, 3: 48000, 4: 44100, 5: 32000, 6: 24000, 7: 22050}


def close(a, b, tol=1e-5):
    try:
        return abs(float(a) - float(b)) <= tol
    except Exception:
        return False


def compare_fields(prefix, rec, parsed, is_output, problems):
    v = parsed["tracks"].get("vide")
    a = parsed["tracks"].get("soun")
    if not v:
        problems.append(f"{prefix}: no video track")
        return
    st = v.get("stsd", {})
    checks = [
        ("width", rec.get("width"), st.get("width")),
        ("height", rec.get("height"), st.get("height")),
        ("profile", rec.get("profile"), PROFILE_NAMES.get(st.get("avc_profile_idc"))),
        ("level", rec.get("level"), st.get("avc_level_idc")),
        ("fps", rec.get("fps"), v.get("fps")),
        ("nb_frames", rec.get("nb_frames"), v.get("nb_frames")),
        ("faststart", rec.get("faststart"), parsed["faststart"]),
        ("video_codec", rec.get("video_codec"), "h264" if st.get("format") == "avc1" else st.get("format")),
    ]
    for name, manifest_val, actual in checks:
        if manifest_val != actual:
            problems.append(f"{prefix}.{name}: manifest={manifest_val!r} actual={actual!r}")
    dur = v.get("edited_duration")
    if not close(rec.get("duration"), dur):
        problems.append(f"{prefix}.duration: manifest={rec.get('duration')!r} actual={dur:.6f}")
    if is_output:
        if rec.get("has_ctts") != v.get("has_ctts"):
            problems.append(f"{prefix}.has_ctts: manifest={rec.get('has_ctts')!r} actual={v.get('has_ctts')!r}")
        if rec.get("top_level_boxes") is not None and rec.get("top_level_boxes") != parsed["top_level_boxes"]:
            problems.append(f"{prefix}.top_level_boxes: manifest={rec.get('top_level_boxes')!r} actual={parsed['top_level_boxes']!r}")
        if rec.get("sync_samples") is not None and rec.get("sync_samples") != v.get("sync_samples"):
            problems.append(f"{prefix}.sync_samples: manifest={rec.get('sync_samples')!r} actual={v.get('sync_samples')!r}")
    has_audio = a is not None
    if rec.get("has_audio") != has_audio:
        problems.append(f"{prefix}.has_audio: manifest={rec.get('has_audio')!r} actual={has_audio!r}")
    if has_audio:
        ast = a.get("stsd", {})
        achecks = [
            ("audio_codec", rec.get("audio_codec"), "aac" if ast.get("format") == "mp4a" and ast.get("object_type_indication") == 0x40 else ast.get("format")),
            ("audio_profile", rec.get("audio_profile"), "LC" if ast.get("aac_object_type") == 2 else f"AOT{ast.get('aac_object_type')}"),
            ("audio_sample_rate", rec.get("audio_sample_rate"), SFI_RATES.get(ast.get("asc_sfi"), ast.get("sample_rate"))),
            ("audio_channels", rec.get("audio_channels"), ast.get("asc_channels", ast.get("channels"))),
        ]
        for name, manifest_val, actual in achecks:
            if manifest_val != actual:
                problems.append(f"{prefix}.{name}: manifest={manifest_val!r} actual={actual!r}")
        adur = a.get("edited_duration")
        if not close(rec.get("audio_duration"), adur):
            problems.append(f"{prefix}.audio_duration: manifest={rec.get('audio_duration')!r} actual={adur:.6f}")


def compute_pack_digest(videos):
    lines = []
    for rec in sorted(videos, key=lambda r: r["index"]):
        lines.append(
            f"{rec['index']}\t{rec['action']}\t{rec['input']['sha256']}\t"
            f"{rec['output']['sha256']}\t{rec['output']['bytes']}\n"
        )
    return hashlib.sha256("".join(lines).encode("ascii")).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--originals", required=True)
    ap.add_argument("--prepared", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--expected-sha", default="370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f")
    args = ap.parse_args(argv)

    repo = Path(args.repo_root)
    originals = Path(args.originals)
    prepared = Path(args.prepared)
    mpath = repo / "analysis" / "video" / "prepared_movies_manifest.json"
    raw = mpath.read_bytes()
    result = {"manifest": {"path": str(mpath), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}}
    problems = []
    if result["manifest"]["sha256"] != args.expected_sha:
        problems.append(f"manifest sha256 {result['manifest']['sha256']} != expected {args.expected_sha}")
    result["manifest"]["crlf"] = raw.count(b"\r\n")
    result["manifest"]["lf_total"] = raw.count(b"\n")
    result["manifest"]["lone_lf"] = raw.replace(b"\r\n", b"").count(b"\n")
    result["manifest"]["ends_crlf"] = raw.endswith(b"\r\n")
    if result["manifest"]["lone_lf"] != 0 or not result["manifest"]["ends_crlf"]:
        problems.append("manifest is not pure CRLF with trailing CRLF")
    doc = json.loads(raw.decode("utf-8"))

    # source manifest pin
    src_manifest = repo / "analysis" / "video" / "extracted_manifest.json"
    result["source_manifest"] = {
        "sha256": sha256_file(src_manifest),
        "bytes": src_manifest.stat().st_size,
        "manifest_pin": doc.get("source_manifest", {}).get("sha256"),
    }
    if result["source_manifest"]["sha256"] != doc.get("source_manifest", {}).get("sha256"):
        problems.append("source_manifest.sha256 pin does not match committed extracted_manifest.json")

    videos = doc.get("videos") or []
    if len(videos) != 85:
        problems.append(f"videos count {len(videos)} != 85")

    per_video = []
    for rec in videos:
        idx = rec["index"]
        vp = []
        ip = Path(args.originals) / rec["source_relpath"]
        op = prepared / rec["output_relpath"]
        entry = {"index": idx, "filename": rec["filename"]}
        # input
        if not ip.is_file():
            vp.append(f"input file missing {ip}")
        else:
            isha = sha256_file(ip)
            ib = ip.stat().st_size
            if isha != rec["input"]["sha256"] or ib != rec["input"]["bytes"]:
                vp.append(f"input payload mismatch: file {ib} {isha} != manifest {rec['input']['bytes']} {rec['input']['sha256']}")
            try:
                pin = parse_mp4(ip)
                compare_fields("input", rec["input"], pin, False, vp)
            except Exception as e:
                vp.append(f"input parse error: {e}")
        # output
        if not op.is_file():
            vp.append(f"output file missing {op}")
        else:
            osha = sha256_file(op)
            ob = op.stat().st_size
            if osha != rec["output"]["sha256"] or ob != rec["output"]["bytes"]:
                vp.append(f"output payload mismatch: file {ob} {osha} != manifest {rec['output']['bytes']} {rec['output']['sha256']}")
            try:
                pout = parse_mp4(op)
                compare_fields("output", rec["output"], pout, True, vp)
            except Exception as e:
                vp.append(f"output parse error: {e}")
        if rec.get("output_relpath") != f"movies/movie_{idx:02d}.mp4":
            vp.append(f"output_relpath {rec.get('output_relpath')!r}")
        if rec.get("app0_path") != f"/app0/movies/movie_{idx:02d}.mp4":
            vp.append(f"app0_path {rec.get('app0_path')!r}")
        if vp:
            entry["problems"] = vp
            problems.extend(f"video[{idx}] {p}" for p in vp)
        entry["ok"] = not vp
        per_video.append(entry)
    result["videos"] = per_video
    result["videos_ok"] = sum(1 for v in per_video if v["ok"])

    # summary
    summary = doc.get("summary", {})
    in_bytes = sum(v["input"]["bytes"] for v in videos)
    out_bytes = sum(v["output"]["bytes"] for v in videos)
    actions = collections.Counter(v["action"] for v in videos)
    in_res = collections.Counter(f"{v['input']['width']}x{v['input']['height']}" for v in videos)
    out_res = collections.Counter(f"{v['output']['width']}x{v['output']['height']}" for v in videos)
    out_prof = collections.Counter(
        f"{v['output']['profile']}@L{int(v['output']['level']) / 10:.1f}" for v in videos
    )
    digest = compute_pack_digest(videos)
    result["summary"] = {
        "input_bytes": in_bytes, "output_bytes": out_bytes,
        "actions": dict(actions), "input_resolutions": dict(in_res),
        "output_resolutions": dict(out_res), "output_profiles": dict(out_prof),
        "pack_digest_recomputed": digest,
        "manifest_pack_digest": summary.get("pack_digest_sha256"),
        "manifest_escalated": summary.get("escalated"),
        "policy": doc.get("policy"),
    }
    if digest != summary.get("pack_digest_sha256"):
        problems.append("pack_digest recomputed != manifest")
    if summary.get("input_bytes") != in_bytes:
        problems.append("summary.input_bytes mismatch")
    if summary.get("output_bytes") != out_bytes:
        problems.append("summary.output_bytes mismatch")
    if dict(actions) != summary.get("actions"):
        problems.append("summary.actions mismatch")
    if dict(out_res) != summary.get("output_resolutions"):
        problems.append("summary.output_resolutions mismatch")
    if dict(out_prof) != summary.get("output_video_profiles"):
        problems.append("summary.output_video_profiles mismatch")
    if summary.get("escalated") != 0:
        problems.append("summary.escalated != 0")
    if summary.get("passed") != 85 or summary.get("failed") != 0:
        problems.append("summary passed/failed mismatch")

    # logos 68/69/70 explicit
    logos = {}
    for idx in (68, 69, 70):
        v = videos[idx]
        logos[v["filename"]] = {
            "index": idx,
            "original": {"bytes": v["input"]["bytes"], "sha256": v["input"]["sha256"],
                          "width": v["input"]["width"], "height": v["input"]["height"],
                          "profile": v["input"]["profile"], "level": v["input"]["level"],
                          "fps": v["input"]["fps"], "nb_frames": v["input"]["nb_frames"],
                          "duration": v["input"]["duration"], "audio": f"{v['input'].get('audio_codec')} {v['input'].get('audio_profile')} {v['input'].get('audio_sample_rate')}Hz {v['input'].get('audio_channels')}ch"},
            "prepared": {"bytes": v["output"]["bytes"], "sha256": v["output"]["sha256"],
                         "width": v["output"]["width"], "height": v["output"]["height"],
                         "profile": v["output"]["profile"], "level": v["output"]["level"],
                         "fps": v["output"]["fps"], "nb_frames": v["output"]["nb_frames"],
                         "duration": v["output"]["duration"], "has_ctts": v["output"]["has_ctts"],
                         "audio": f"{v['output'].get('audio_codec')} {v['output'].get('audio_profile')} {v['output'].get('audio_sample_rate')}Hz {v['output'].get('audio_channels')}ch"},
            "action": v["action"], "e04_action": v["e04_action"],
        }
    result["logos"] = logos
    result["problems"] = problems
    result["ok"] = not problems
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": result["ok"], "videos_ok": result["videos_ok"], "problems": len(problems),
                      "manifest_sha256": result["manifest"]["sha256"], "pack_digest": digest,
                      "input_bytes": in_bytes, "output_bytes": out_bytes}, indent=1))
    for p in problems[:30]:
        print(" PROBLEM:", p)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
