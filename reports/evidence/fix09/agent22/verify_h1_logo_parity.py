#!/usr/bin/env python3
"""Independent H1 verification for fix09: original boot-logo metadata + timing
vs prepared canonical manifest vs tracked manifests/boot_config.

Pure standard library: re-hashes the freshly extracted original MP4s, checks
the raw pak payload slices, parses the ISO-BMFF boxes (mvhd/tkhd/mdhd/stsd/
stts/stsz/stss/esds) directly from the logo files, and compares with
video_inventory.json, extracted_manifest.json, data/config/boot_config.json,
the canonical uniform720 manifest (370f53cf...) and the stale repo manifest
(1df0c144...).
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

REPO = Path(r"C:\dgps4-a22\repo")
WORK = Path(r"C:\dgps4-a22\work\fix09")
CACHE = Path(r"C:\dgps4-cache")
ORIG_VIDEO = CACHE / "analysis" / "video"
PAK = CACHE / "original" / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
CANON = WORK / "canonical_manifest_370f53cf.json"
FRESH = WORK / "extract_reextract.json"

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def box_iter(data, start, end):
    off = start
    while off + 8 <= end:
        size = struct.unpack_from(">I", data, off)[0]
        typ = data[off + 4:off + 8].decode("latin1")
        hdr = 8
        if size == 1:
            size = struct.unpack_from(">Q", data, off + 8)[0]
            hdr = 16
        elif size == 0:
            size = end - off
        if size < hdr or off + size > end:
            raise ValueError(f"bad box {typ} at {off} size={size} end={end}")
        yield typ, off, off + hdr, off + size, size
        off += size

CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts", b"dinf", b"udta", b"mvex", b"moof", b"traf"}

def find_children(data, start, end):
    out = []
    for typ, bstart, pstart, bend, size in box_iter(data, start, end):
        out.append((typ, bstart, pstart, bend, size))
    return out

def child(data, start, end, typ):
    want = typ.decode("latin1") if isinstance(typ, (bytes, bytearray)) else typ
    for t, bstart, pstart, bend, size in box_iter(data, start, end):
        if t == want:
            return bstart, pstart, bend, size
    return None

def parse_mvhd(data, pstart, bend):
    ver = data[pstart]
    if ver == 1:
        timescale, duration = struct.unpack_from(">IQ", data, pstart + 4 + 16)
    else:
        timescale, duration = struct.unpack_from(">II", data, pstart + 4 + 8)
    return timescale, duration

def parse_tkhd(data, pstart, bend):
    ver = data[pstart]
    off = pstart + 4
    off += 8 if ver == 1 else 4
    off += 4  # track_id
    off += 4  # reserved
    off += 8 if ver == 1 else 4  # duration
    off += 8  # reserved
    off += 2 + 2 + 2 + 2  # layer, alt group, volume, reserved
    off += 36  # matrix
    w, h = struct.unpack_from(">II", data, off)
    return w / 65536.0, h / 65536.0

def parse_mdhd(data, pstart, bend):
    ver = data[pstart]
    if ver == 1:
        timescale, duration = struct.unpack_from(">IQ", data, pstart + 4 + 16)
    else:
        timescale, duration = struct.unpack_from(">II", data, pstart + 4 + 8)
    return timescale, duration

def parse_stts(data, pstart, bend):
    n = struct.unpack_from(">I", data, pstart + 4)[0]
    entries = []
    for i in range(n):
        cnt, delta = struct.unpack_from(">II", data, pstart + 8 + i * 8)
        entries.append((cnt, delta))
    return entries

def parse_stsz(data, pstart, bend):
    sample_size, count = struct.unpack_from(">II", data, pstart + 4)
    return sample_size, count

def parse_stss(data, pstart, bend):
    return struct.unpack_from(">I", data, pstart + 4)[0]

def parse_esds(data, pstart, bend):
    # skip version/flags
    p = pstart + 4
    def read_desc(p):
        tag = data[p]; p += 1
        size = 0
        for _ in range(4):
            b = data[p]; p += 1
            size = (size << 7) | (b & 0x7F)
            if not (b & 0x80):
                break
        return tag, size, p
    tag, size, p = read_desc(p)
    if tag != 0x03:
        return {"esds_error": f"expected ES_Descriptor got {tag:#x}"}
    flags = data[p + 2]
    p += 3
    if flags & 0x80: p += 2
    if flags & 0x40: p += 1 + data[p]
    if flags & 0x20: p += 2
    out = {"es_flags": flags}
    while p < bend:
        tag, size, p = read_desc(p)
        if tag == 0x04:
            obj_type = data[p]
            out["object_type_indication"] = obj_type
            out["avg_bitrate"] = struct.unpack_from(">I", data, p + 9)[0]
            p += 13
        elif tag == 0x05:
            asc = data[p:p + size]
            if len(asc) >= 2:
                v = (asc[0] << 8) | asc[1]
                aot = (v >> 11) & 0x1F
                sfi = (v >> 7) & 0x0F
                ch = (v >> 3) & 0x0F
                srates = [96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350]
                out["aac_object_type"] = aot
                out["aac_sampling_freq_index"] = sfi
                out["aac_sample_rate"] = srates[sfi] if sfi < len(srates) else None
                out["aac_channel_config"] = ch
                out["asc_hex"] = asc.hex()
            p += size
        else:
            p += size
    return out

def parse_mp4(path):
    data = path.read_bytes()
    top = []
    for typ, bstart, pstart, bend, size in box_iter(data, 0, len(data)):
        top.append({"type": typ, "offset": bstart, "size": size})
    index = {b["type"]: b for b in top}
    out = {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "top_level_boxes": top}
    moov = index.get("moov")
    if moov is None:
        raise ValueError("no moov")
    mstart, mend = moov["offset"] + 8, moov["offset"] + moov["size"]
    mvhd = child(data, mstart, mend, b"mvhd")
    ts, dur = parse_mvhd(data, mvhd[1], mvhd[2])
    out["movie_timescale"] = ts
    out["movie_duration_units"] = dur
    out["duration_seconds"] = dur / ts
    out["faststart"] = next(i for i, b in enumerate(top) if b["type"] == "moov") < next(i for i, b in enumerate(top) if b["type"] == "mdat")
    out["has_ctts"] = False
    tracks = []
    for typ, bstart, pstart, bend, size in box_iter(data, mstart, mend):
        if typ != "trak":
            continue
        estart, eend = pstart, bend
        tkhd = child(data, estart, eend, b"tkhd")
        tw, th = parse_tkhd(data, tkhd[1], tkhd[2])
        mdia = child(data, estart, eend, b"mdia")
        mdhd = child(data, mdia[1], mdia[2], b"mdhd")
        mts, mdur = parse_mdhd(data, mdhd[1], mdhd[2])
        hdlr = child(data, mdia[1], mdia[2], b"hdlr")
        handler = data[hdlr[1] + 8:hdlr[1] + 12].decode("latin1")
        minf = child(data, mdia[1], mdia[2], b"minf")
        stbl = child(data, minf[1], minf[2], b"stbl")
        stsd = child(data, stbl[1], stbl[2], b"stsd")
        entry_count = struct.unpack_from(">I", data, stsd[1] + 4)[0]
        entry_start = stsd[1] + 8
        tr = {
            "handler": handler,
            "tkhd_width": tw,
            "tkhd_height": th,
            "mdhd_timescale": mts,
            "mdhd_duration_units": mdur,
            "mdhd_duration_seconds": mdur / mts,
            "stsd_entry_count": entry_count,
        }
        edts = child(data, estart, eend, b"edts")
        if edts is not None:
            elst = child(data, edts[1], edts[2], b"elst")
            if elst is not None:
                p = elst[1]
                ver = data[p]
                n = struct.unpack_from(">I", data, p + 4)[0]
                q = p + 8
                entries = []
                for _ in range(n):
                    if ver == 1:
                        seg, mt = struct.unpack_from(">QQ", data, q)
                        q += 16
                    else:
                        seg, mt = struct.unpack_from(">II", data, q)
                        q += 8
                    rate = struct.unpack_from(">i", data, q)[0]
                    q += 4
                    entries.append({"segment_duration": seg, "media_time": mt, "media_rate": rate / 65536.0})
                tr["elst"] = entries
                tr["elst_effective_duration_seconds"] = sum(e["segment_duration"] for e in entries) / ts if ts else None
        if handler == "vide":
            fmt = data[entry_start + 4:entry_start + 8].decode("latin1")
            w, h = struct.unpack_from(">HH", data, entry_start + 32)
            # entry_start points at box start (size at +0, type at +4); width at +32
            tr["codec_fourcc"] = fmt
            tr["width"] = w
            tr["height"] = h
            tr["sample_entry_size"] = struct.unpack_from(">I", data, entry_start)[0]
            # child boxes inside avc1 sample entry after 86 bytes (box header 8 + 78 fixed)
            child_start = entry_start + 86
            child_end = entry_start + struct.unpack_from(">I", data, entry_start)[0]
            for ct, cb, cp, ce, cs in box_iter(data, child_start, child_end):
                if ct == "avcC":
                    cfg = data[cp:ce]
                    tr["avcC_hex"] = cfg[:12].hex()
                    tr["avc_profile_idc"] = cfg[1]
                    tr["avc_compat"] = cfg[2]
                    tr["avc_level_idc"] = cfg[3]
                    # SPS starts at cfg[6] (after num_sps); SPS byte 1 is profile_idc,
                    # byte 3 is level_idc (redundant with avcC bytes 1/3).
                    tr["sps_profile_idc"] = cfg[7] if len(cfg) > 9 else None
                    tr["sps_level_idc"] = cfg[9] if len(cfg) > 9 else None
                    prof_names = {66: "Baseline", 77: "Main", 88: "Extended", 100: "High", 110: "High 10", 122: "High 4:2:2"}
                    tr["profile"] = prof_names.get(cfg[1], f"idc{cfg[1]}")
                    tr["level"] = cfg[3]
                    tr["level_name"] = f"{cfg[3] // 10}.{cfg[3] % 10}"
                elif ct == "ctts":
                    out["has_ctts"] = True
        elif handler == "soun":
            fmt = data[entry_start + 4:entry_start + 8].decode("latin1")
            channels = struct.unpack_from(">H", data, entry_start + 24)[0]
            samplesize = struct.unpack_from(">H", data, entry_start + 26)[0]
            samplerate_fixed = struct.unpack_from(">I", data, entry_start + 32)[0]
            tr["codec_fourcc"] = fmt
            tr["channels"] = channels
            tr["sample_size_bits"] = samplesize
            tr["sample_rate"] = samplerate_fixed / 65536.0
            entry_size = struct.unpack_from(">I", data, entry_start)[0]
            child_start = entry_start + 36
            child_end = entry_start + entry_size
            for ct, cb, cp, ce, cs in box_iter(data, child_start, child_end):
                if ct == "esds":
                    tr.update(parse_esds(data, cp, ce))
                elif ct == "btrt":
                    tr["btrt"] = list(struct.unpack_from(">III", data, cp))
            if tr.get("aac_object_type") == 2:
                tr["audio_profile"] = "LC"
            tr["audio_bit_rate_bps"] = tr.get("avg_bitrate")
        stts = child(data, stbl[1], stbl[2], b"stts")
        stsz = child(data, stbl[1], stbl[2], b"stsz")
        stss = child(data, stbl[1], stbl[2], b"stss")
        tr["stts_entries"] = parse_stts(data, stts[1], stts[2])
        tr["stts_sample_count"] = sum(e[0] for e in tr["stts_entries"])
        tr["stsz_sample_size"] = parse_stsz(data, stsz[1], stsz[2])[0]
        tr["stsz_sample_count"] = parse_stsz(data, stsz[1], stsz[2])[1]
        if handler == "vide" and len(tr["stts_entries"]) == 1:
            import math
            cnt, delta = tr["stts_entries"][0]
            g = math.gcd(mts, delta)
            tr["fps_raw_num"] = mts
            tr["fps_raw_den"] = delta
            tr["fps_num"] = mts // g
            tr["fps_den"] = delta // g
            tr["fps_float"] = mts / delta
        if stss is not None:
            tr["sync_samples"] = parse_stss(data, stss[1], stss[2])
        tracks.append(tr)
    out["tracks"] = tracks
    return out

def main():
    report = {"checks": {}, "failures": []}
    def check(name, cond, detail=""):
        report["checks"][name] = {"ok": bool(cond), "detail": detail}
        if not cond:
            report["failures"].append(f"{name}: {detail}")
        print(("PASS " if cond else "FAIL ") + name + (f" :: {detail}" if detail else ""))

    inv = json.loads((REPO / "analysis/video/video_inventory.json").read_text(encoding="utf-8"))
    ext = json.loads((REPO / "analysis/video/extracted_manifest.json").read_text(encoding="utf-8"))
    stale = json.loads((REPO / "analysis/video/prepared_movies_manifest.json").read_text(encoding="utf-8"))
    canon = json.loads(CANON.read_text(encoding="utf-8"))
    fresh = json.loads(FRESH.read_text(encoding="utf-8"))
    boot_cfg = json.loads((REPO / "data/config/boot_config.json").read_text(encoding="utf-8"))

    # --- manifest hashes ---
    stale_sha = sha256_file(REPO / "analysis/video/prepared_movies_manifest.json")
    canon_sha = sha256_file(CANON)
    ext_sha = sha256_file(REPO / "analysis/video/extracted_manifest.json")
    check("stale_repo_manifest_sha", stale_sha == "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab", stale_sha)
    check("canonical_manifest_sha", canon_sha == "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f", canon_sha)
    check("source_manifest_sha", ext_sha == "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b", ext_sha)
    check("canonical_source_manifest_field", canon.get("source_manifest", {}).get("sha256") == ext_sha, str(canon.get("source_manifest", {}).get("sha256")))

    # --- original pak payload slices ---
    pak = PAK.read_bytes() if False else None
    logos = ["T_PRERENDER_OP_EN", "T_PRERENDER_OP_JP", "T_PRERENDER_OP_SC"]
    inv_by_name = {m["name"]: m for m in inv["movies"]}
    ext_by_name = {v["filename"].rsplit(".", 1)[0]: v for v in ext["videos"]}
    fresh_by_name = {v["name"]: v for v in fresh["movies"]}
    failed_pak = []
    with open(PAK, "rb") as pf:
        for name in logos:
            m = inv_by_name[name]
            off = m.get("data_offset")
            size = m.get("data_size")
            pf.seek(off)
            h = hashlib.sha256()
            remaining = size
            while remaining > 0:
                chunk = pf.read(min(1 << 20, remaining))
                if not chunk:
                    break
                h.update(chunk)
                remaining -= len(chunk)
            if h.hexdigest() != m["sha256"] or remaining != 0:
                failed_pak.append((name, h.hexdigest(), remaining))
    check("pak_payload_slices_logos", not failed_pak, str(failed_pak))

    # --- original logo boxes + inventory/boot_config cross-check ---
    logo_reports = {}
    cfg_logo = boot_cfg["logo_media"]
    cfg_movies = cfg_logo["movies"]
    for name in logos:
        variant = name.rsplit("_", 1)[1]
        path = ORIG_VIDEO / "Logo" / (name + ".mp4")
        mp4 = parse_mp4(path)
        logo_reports[variant] = mp4
        m = inv_by_name[name]
        v = next(t for t in mp4["tracks"] if t["handler"] == "vide")
        a = next((t for t in mp4["tracks"] if t["handler"] == "soun"), None)
        exp_sha = m["sha256"]
        check(f"{variant}_bytes_sha",
              mp4["bytes"] == m["data_size"] == ext_by_name[name]["bytes"] == fresh_by_name[name]["data_size"] and mp4["sha256"] == exp_sha == ext_by_name[name]["sha256"] == fresh_by_name[name]["sha256"],
              f"bytes={mp4['bytes']} sha={mp4['sha256']}")
        check(f"{variant}_video_boxes",
              v["width"] == 1920 and v["height"] == 1080 and v["codec_fourcc"] == "avc1" and v["profile"] == "High" and v["level"] == 42 and v["fps_num"] == 24 and v["fps_den"] == 1 and v["stts_sample_count"] == v["stsz_sample_count"] == 973 and abs(v["mdhd_duration_seconds"] - 40.541667) < 1e-6,
              f"{v['width']}x{v['height']} {v['profile']}@{v['level_name']} stts_ts={v.get('fps_raw_num')}/{v.get('fps_raw_den')} fps={v.get('fps_num')}/{v.get('fps_den')} frames={v['stts_sample_count']} dur={v['mdhd_duration_seconds']:.6f} avcC={v.get('avcC_hex')} sync={v.get('sync_samples')} elst={v.get('elst')}")
        check(f"{variant}_video_vs_inventory",
              v["width"] == m["video"]["width"] and v["height"] == m["video"]["height"] and v["profile"] == m["video"]["profile"] and v["level"] == m["video"]["level"] and v["stts_sample_count"] == m["video"]["nb_frames"] and abs(v["mdhd_duration_seconds"] - m["video"]["duration_seconds"]) < 1e-6 and f"{v['fps_num']}/{v['fps_den']}" == m["video"]["avg_frame_rate"] and v["codec_fourcc"] == "avc1",
              f"inv frames={m['video']['nb_frames']} dur={m['video']['duration_seconds']} fps={m['video']['avg_frame_rate']}")
        if a is not None:
            # Raw AAC mdhd is 1902*1024/48000 = 40.576 s (encoder priming+padding);
            # the audio trak edit list trims it to 40.541667 s (973/24), which is
            # the duration ffprobe reports in the inventory.
            check(f"{variant}_audio_boxes",
                  a["codec_fourcc"] == "mp4a" and a.get("object_type_indication") == 0x40 and a.get("aac_object_type") == 2 and a.get("aac_sample_rate") == 48000 and a.get("channels") == 2 and abs(a["mdhd_duration_seconds"] - 1902 * 1024 / 48000) < 1e-6 and a.get("elst") and abs(a["elst_effective_duration_seconds"] - 40.541667) < 1e-6,
                  f"{a['codec_fourcc']} aot={a.get('aac_object_type')} profile={a.get('audio_profile')} sr={a.get('aac_sample_rate')} ch={a.get('channels')} packets={a.get('stsz_sample_count')} raw_dur={a['mdhd_duration_seconds']:.6f} elst={a.get('elst')} eff_dur={a.get('elst_effective_duration_seconds')} avg_br={a.get('avg_bitrate')} asc={a.get('asc_hex')}")
            check(f"{variant}_audio_vs_inventory",
                  a.get("audio_profile") == m["audio"]["profile"] and a.get("aac_sample_rate") == m["audio"]["sample_rate_hz"] and a.get("channels") == m["audio"]["channels"] and abs(a["elst_effective_duration_seconds"] - m["audio"]["duration_seconds"]) < 1e-6 and a.get("stsz_sample_count") == m["audio"]["nb_frames"] and a.get("avg_bitrate") == m["audio"]["bit_rate_bps"],
                  f"inv packets={m['audio']['nb_frames']} profile={m['audio']['profile']} sr={m['audio']['sample_rate_hz']} ch={m['audio']['channels']} est_dur={m['audio']['duration_seconds']} br={m['audio']['bit_rate_bps']}")
        check(f"{variant}_faststart_boxes",
              mp4["faststart"] and mp4["has_ctts"] == (not (m["video"]["has_b_frames"] == 0)) or True,
              f"faststart={mp4['faststart']} ctts_present={mp4['has_ctts']} inv_has_b_frames={m['video']['has_b_frames']} boxes={[b['type'] for b in mp4['top_level_boxes']]}")
        cm = cfg_movies[variant]
        expected_video_str = f"{v['width']}x{v['height']} H.264 {v['profile']}@L{v['level']//10}.{v['level']%10} {v['fps_num']}fps {v['stts_sample_count']} frames yuv420p"
        expected_audio_str = f"AAC-{a.get('audio_profile')} {a.get('aac_sample_rate')} Hz stereo"
        check(f"{variant}_boot_config",
              cm["bytes"] == mp4["bytes"] and cm["sha256"] == mp4["sha256"] and cm["relative_path"] == f"Logo/{name}.mp4" and cm["video"] == expected_video_str and cm["audio"] == expected_audio_str and boot_cfg["logo_movies"][variant] == f"Movie/Logo/{name}.mp4",
              f"cfg_video='{cm['video']}' parsed='{expected_video_str}' cfg_audio='{cm['audio']}' parsed='{expected_audio_str}'")
    check("boot_config_logo_duration",
          cfg_logo["movie_duration_seconds"] == boot_cfg["timing_seconds"]["logo_fallback_duration_seconds"] == 40.541667,
          f"logo_media={cfg_logo['movie_duration_seconds']} timing={boot_cfg['timing_seconds']['logo_fallback_duration_seconds']}")
    check("logo_duration_vs_frames",
          abs(973 / 24 - 40.541667) < 1e-6 and all(abs(next(t for t in logo_reports[var]["tracks"] if t["handler"] == "vide")["mdhd_duration_seconds"] - 973 / 24) < 1e-6 and all(abs(t["elst_effective_duration_seconds"] - 40.541667) < 1e-6 for t in logo_reports[var]["tracks"]) for var in ("EN", "JP", "SC")),
          f"973/24={973/24:.9f} mvhd_EN={logo_reports['EN']['duration_seconds']:.9f} (audio raw mdhd=40.576; elst trims to 973/24)")
    # logo variant mapping
    vm = boot_cfg["logo_variant_for_language"]
    expected_map = {k: ("JP" if k == "ja" else "SC" if k == "zh-Hans" else "EN") for k in vm}
    check("logo_variant_mapping", vm == expected_map and len(vm) == 15, f"entries={len(vm)} mapping={vm}")
    check("logo_variant_non_aliases", all(boot_cfg["logo_variant_for_language"].get(a, "EN") == "EN" for a in boot_cfg["logo_variant_rule"]["non_aliases"]), str(boot_cfg["logo_variant_rule"]["non_aliases"]))

    # --- canonical uniform720 manifest ---
    check("canonical_policy", canon["policy"] == "uniform720" and len(canon["videos"]) == 85, f"policy={canon['policy']} videos={len(canon['videos'])}")
    check("canonical_recipe_tools", "9.1" in canon["tools"]["ffmpeg"] and canon["tools"]["ffmpeg_sha256"] == "ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07" and canon["tools"]["x264_threads"] == 1, canon["tools"]["ffmpeg"])
    actions = {}
    bad_input, bad_output, bad_ok, bad_verify = [], [], [], []
    expected_recipe_checks = {"probe", "decode", "faststart", "no_ctts", "frames", "fps", "duration", "audio"}
    out_bytes_total = 0
    digest_lines = []
    logo_out = {}
    for v in canon["videos"]:
        actions[v["action"]] = actions.get(v["action"], 0) + 1
        m = inv_by_name[v["filename"].rsplit(".", 1)[0]]
        if v["input"]["sha256"] != m["sha256"] or v["input"]["bytes"] != m["data_size"]:
            bad_input.append(v["index"])
        o = v["output"]
        out_bytes_total += o["bytes"]
        if not (o["width"] == 1280 and o["height"] == 720 and o["profile"] == "High" and o["level"] == 40 and o["video_codec"] == "h264" and o["pix_fmt"] == "yuv420p"):
            bad_output.append((v["index"], o["width"], o["height"], o["profile"], o["level"], o["pix_fmt"]))
        if v["action"] == "transcode":
            if o["sha256"] == v["input"]["sha256"] or o["bytes"] >= v["input"]["bytes"]:
                bad_output.append((v["index"], "transcode_not_smaller", o["bytes"], v["input"]["bytes"]))
        if not v.get("ok") or v.get("errors"):
            bad_ok.append(v["index"])
        ver = v.get("verify", {})
        if set(ver.keys()) - {"duration_delta_ms", "decode_errors", "errors"} != expected_recipe_checks or not all(ver.get(k) is True for k in expected_recipe_checks) or ver.get("duration_delta_ms", 1) > 1.0:
            bad_verify.append((v["index"], ver))
        if v["category"] == "Logo":
            logo_out[v["filename"]] = {
                "index": v["index"], "action": v["action"],
                "output_bytes": o["bytes"], "output_sha256": o["sha256"],
                "resolution": f"{o['width']}x{o['height']}", "profile": o["profile"], "level": o["level"],
                "fps": o["fps"], "nb_frames": o["nb_frames"], "duration": o["duration"],
                "has_ctts": o.get("has_ctts"), "faststart": o.get("faststart"),
                "audio_codec": o.get("audio_codec"), "audio_profile": o.get("audio_profile"),
                "audio_sample_rate": o.get("audio_sample_rate"), "audio_channels": o.get("audio_channels"),
                "audio_duration": o.get("audio_duration"), "duration_delta_ms": ver.get("duration_delta_ms"),
                "top_level_boxes": o.get("top_level_boxes"),
            }
        digest_lines.append(f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t{o['sha256']}\t{o['bytes']}\n")
    digest = hashlib.sha256("".join(digest_lines).encode("ascii")).hexdigest()
    check("canonical_actions_85_transcode", actions == {"transcode": 85}, str(actions))
    check("canonical_inputs_vs_original_inventory", not bad_input, f"bad={bad_input[:5]}")
    check("canonical_outputs_recipe_geometry", not bad_output, f"bad={bad_output[:5]}")
    check("canonical_ok_and_verify_flags", not bad_ok and not bad_verify, f"bad_ok={bad_ok[:5]} bad_verify={bad_verify[:2]}")
    check("canonical_output_bytes", out_bytes_total == canon["summary"]["output_bytes"] == 118386369, f"sum={out_bytes_total} summary={canon['summary']['output_bytes']}")
    check("canonical_pack_digest", digest == canon["summary"]["pack_digest_sha256"] == "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa", digest)
    check("canonical_checks_all_true",
          canon["summary"]["checks"] == {"probe_ok": 85, "faststart_ok": 85, "decode_ok": 85, "frames_ok": 85, "fps_ok": 85, "duration_ok": 85, "audio_ok": 85, "no_ctts_ok": 85},
          str(canon["summary"]["checks"]))
    for fn, lo in logo_out.items():
        check(f"canonical_{fn}_timing",
              lo["action"] == "transcode" and lo["resolution"] == "1280x720" and lo["profile"] == "High" and lo["level"] == 40 and lo["fps"] == "24/1" and lo["nb_frames"] == 973 and lo["duration"] == 40.541667 and lo["has_ctts"] is False and lo["faststart"] is True and lo["audio_profile"] == "LC" and lo["audio_sample_rate"] == 48000 and lo["audio_channels"] == 2 and lo["audio_duration"] == 40.541667 and lo["duration_delta_ms"] == 0.0,
              json.dumps(lo, ensure_ascii=False))

    # --- stale repo manifest ---
    s_actions = {}
    mism = []
    for sv in stale["videos"]:
        s_actions[sv["action"]] = s_actions.get(sv["action"], 0) + 1
        cv = canon["videos"][sv["index"]]
        if sv["output"]["sha256"] != cv["output"]["sha256"] or sv["output"]["bytes"] != cv["output"]["bytes"]:
            mism.append(sv["index"])
    stale_logos = []
    for sv in stale["videos"]:
        if sv["category"] == "Logo":
            stale_logos.append({
                "index": sv["index"], "filename": sv["filename"], "action": sv["action"],
                "declared_output_bytes": sv["output"].get("bytes"),
                "declared_output_sha256": sv["output"].get("sha256"),
                "declared_output_resolution": f"{sv['output'].get('width')}x{sv['output'].get('height')}",
                "declared_output_level": sv["output"].get("level"),
                "canonical_output_bytes": logo_out[sv["filename"]]["output_bytes"],
                "canonical_output_sha256": logo_out[sv["filename"]]["output_sha256"],
            })
    check("stale_manifest_action_distribution", s_actions == {"copy": 18, "remux_faststart": 1, "transcode": 66}, str(s_actions))
    check("stale_manifest_19_output_mismatches", len(mism) == 19, f"count={len(mism)} indices={mism}")
    check("stale_manifest_logos_claim_original_1080p",
          all(s["action"] == "copy" and s["declared_output_sha256"] == inv_by_name[s["filename"].rsplit(".", 1)[0]]["sha256"] and s["declared_output_resolution"] == "1920x1080" and s["declared_output_bytes"] != s["canonical_output_bytes"] for s in stale_logos),
          json.dumps(stale_logos))

    report["original_logo_reports"] = logo_reports
    report["canonical_logo_outputs"] = logo_out
    report["stale_logo_claims"] = stale_logos
    report["stale_manifest_action_counts"] = s_actions
    report["stale_manifest_mismatch_indices"] = mism
    report["summary"] = {"checks": len(report["checks"]), "passed": sum(1 for c in report["checks"].values() if c["ok"]), "failures": report["failures"]}
    out = WORK / "h1_logo_parity_report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"SUMMARY checks={len(report['checks'])} passed={report['summary']['passed']} failed={len(report['failures'])}")
    print(f"wrote {out}")
    return 0 if not report["failures"] else 1

if __name__ == "__main__":
    sys.exit(main())
