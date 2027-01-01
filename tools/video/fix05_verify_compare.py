#!/usr/bin/env python3
"""Compare owner-snapshot demuxer/AacDecoder results against the independent
FDK probe and the FFmpeg 9.1 reference evidence (fix05 helper a47 round 2)."""
import hashlib
import json
import math
import struct
from pathlib import Path

import numpy as np

WORK = Path(r"C:\dgps4-a47\work")
VERIFY = WORK / "fix05" / "owner_verify" / "out"
INDEP = WORK / "fix05" / "indep"
PROBE_PATH = WORK / "wt-a47-r2" / "reports" / "evidence" / "fix05" / "original_media_probe.json"

owner = [json.loads(l) for l in open(VERIFY / "verify.jsonl", encoding="utf-8").read().splitlines()[1:]]
indep = [json.loads(l) for l in open(INDEP / "indep.jsonl", encoding="utf-8").read().splitlines()]
probe = {m["filename"]: m for m in json.load(open(PROBE_PATH, encoding="utf-8"))["movies"]}

print("owner records", len(owner), "indep", len(indep), "probe", len(probe))
by_name_indep = {Path(r["rel"]).name: r for r in indep}

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

mismatches = []
silent_hash_match = 0
silent_hash_mismatch = []
presented_not_all_zero = []
non_silent = []
frames_total = 0
aus_total = 0
padding_total = 0

for o in owner:
    name = o["filename"]
    ind = by_name_indep[name]
    ir = ind["result"]
    pm = probe[name]
    rel = o["rel"]
    def mm(msg):
        mismatches.append((name, msg))

    if not o["opened"]:
        mm(f"owner open failed: {o['openError']}")
        continue
    if ir.get("audioPresent") != o["audio"]["present"]:
        mm(f"audioPresent owner={o['audio']['present']} indep={ir.get('audioPresent')}")
    if not o["audio"]["present"]:
        continue

    a = o["audio"]
    if a["sampleCount"] != ir["samples"]:
        mm(f"sampleCount owner={a['sampleCount']} indep={ir['samples']}")
    if a["timescale"] != ir["timescale"]:
        mm(f"timescale owner={a['timescale']} indep={ir['timescale']}")
    if a["ascHex"] != ir["asc"]:
        mm(f"asc owner={a['ascHex']} indep={ir['asc']}")
    if a["sampleRate"] != ir["stsdSampleRate"]:
        mm(f"sampleRate owner={a['sampleRate']} indep={ir['stsdSampleRate']}")
    if a["channels"] != ir["stsdChannels"]:
        mm(f"channels owner={a['channels']} indep={ir['stsdChannels']}")
    if a["editMediaTime"] != ir["elstMediaTime"]:
        mm(f"editMediaTime owner={a['editMediaTime']} indep={ir['elstMediaTime']}")

    # duration vs ffprobe audio.duration
    ff_dur = pm.get("probe", {}).get("audio", {}).get("duration")
    if ff_dur is not None and abs(a["durationSeconds"] - ff_dur) > 1e-4:
        mm(f"durationSeconds owner={a['durationSeconds']} ffprobe={ff_dur}")
    # presentation frames via durationSeconds and via ffprobe duration
    dec = o.get("decode") or {}
    if not dec.get("openOk"):
        mm(f"AacDecoder open failed: {dec.get('openError')}")
        continue
    if dec.get("okAus") != a["sampleCount"] or dec.get("errAus", 0) != 0:
        mm(f"decode okAus={dec.get('okAus')}/{a['sampleCount']} errAus={dec.get('errAus')} firstErr={dec.get('firstErr')}")
    if dec.get("rawFrames") != ir["pcmFramesPerCh"]:
        mm(f"rawFrames owner={dec.get('rawFrames')} indep={ir['pcmFramesPerCh']}")
    exp_frames = ir["elstSegmentDuration"]  # placeholder; replaced below by ffprobe duration
    if ff_dur is not None:
        target_ff = round(ff_dur * a["sampleRate"])
        if abs(target_ff - dec.get("targetFrames", -1)) > 1:
            mm(f"targetFrames owner={dec.get('targetFrames')} ffprobe={target_ff} (dur {ff_dur})")
    if dec.get("headTrim") != 1024:
        mm(f"headTrim owner={dec.get('headTrim')} expected 1024")
    if dec.get("paddedFrames", 0) != 0:
        mm(f"paddedFrames={dec.get('paddedFrames')}")
    if dec.get("infoAfter", {}).get("outputDelay") != 1024:
        mm(f"outputDelay={dec.get('infoAfter', {}).get('outputDelay')}")

    aus_total += dec.get("okAus", 0)
    frames_total += dec.get("presentedFrames", 0)
    padding_total += dec.get("paddedFrames", 0)

    # presented PCM vs ffmpeg reference hash
    pcm_path = VERIFY / dec["pcmFile"]
    sha = sha256_file(pcm_path)
    ref_sha = pm.get("decoded_audio_hash_sha256")
    expected_bytes = dec["presentedFrames"] * a["channels"] * 2
    actual_bytes = pcm_path.stat().st_size
    if actual_bytes != expected_bytes:
        mm(f"pcm bytes {actual_bytes} != frames*ch*2 {expected_bytes}")
    if sha == ref_sha:
        if dec["presentedAllZero"]:
            silent_hash_match += 1
        else:
            non_silent.append((name, "exact hash match", 0, 0.0, dec["presentedFrames"]))
    else:
        if dec["presentedAllZero"]:
            silent_hash_mismatch.append((name, dec["presentedFrames"], sha, ref_sha))
        else:
            non_silent.append((name, "HASH DIFF", dec["presentedFrames"], dec["presentedPeak"], None))
        if dec["presentedAllZero"]:
            mm(f"silent pcm sha {sha[:16]} != ffmpeg ref {str(ref_sha)[:16]} frames={dec['presentedFrames']}")
        else:
            # logos expected non-identical (max 4 LSB vs FFmpeg)
            pass

    # derived ffmpeg audio duration and nb_frames? check reference hash type
    if not dec["presentedAllZero"]:
        # compare against ffmpeg PCM reference if we have it for logos
        pass

print("total AUs decoded", aus_total, "total presented frames", frames_total, "total padded", padding_total)
print("silent tracks with exact FFmpeg PCM hash match:", silent_hash_match)
print("silent hash mismatches:", len(silent_hash_mismatch))
for x in silent_hash_mismatch[:10]:
    print("  ", x)
print("non-silent tracks:", len(non_silent))
for x in non_silent:
    print("  ", x)
print("metadata/decode mismatches:", len(mismatches))
for x in mismatches[:40]:
    print("  ", x)

# Detailed logo comparisons vs FFmpeg PCM (EN reference matches all 3 logos)
ff_logo = np.fromfile(WORK / "fix05" / "aac" / "pcm" / "logo_en_ff.pcm", dtype="<i2")
print("ffmpeg logo pcm frames", len(ff_logo) // 2)
for o in owner:
    if o["filename"] in ("T_PRERENDER_OP_EN.mp4", "T_PRERENDER_OP_JP.mp4", "T_PRERENDER_OP_SC.mp4"):
        dec = o["decode"]
        p = np.fromfile(VERIFY / dec["pcmFile"], dtype="<i2")
        n = min(len(p), len(ff_logo))
        d = p[:n].astype(np.int32) - ff_logo[:n].astype(np.int32)
        ad = np.abs(d)
        sig = ff_logo[:n].astype(np.float64)
        noise = d.astype(np.float64)
        snr = 10 * math.log10(float(np.sum(sig * sig)) / float(np.sum(noise * noise)))
        print(f"{o['filename']}: frames={len(p)//2} maxabs={int(ad.max())} meanabs={float(ad.mean()):.4f} "
              f"exact={100.0*float((ad==0).mean()):.3f}% snr={snr:.3f}dB sha256={sha256_file(VERIFY/dec['pcmFile'])}")

# movie0 silent checks
o0 = [o for o in owner if o["filename"] == "T_EVENT_010_090.mp4"][0]
print("movie0 presented frames", o0["decode"]["presentedFrames"], "raw", o0["decode"]["rawFrames"],
      "allZero", o0["decode"]["presentedAllZero"], "sha", sha256_file(VERIFY / o0["decode"]["pcmFile"]))
