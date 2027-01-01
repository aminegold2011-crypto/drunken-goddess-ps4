#!/usr/bin/env python3
"""Generate fix05 agent-30 evidence files from verified local artifacts.

Run from the worktree root (C:/dgps4-a30/work/wt_fix05). All hashes/probes are
recomputed from files on disk where feasible; copied repo evidence is labelled
as external (other agents' logs), never re-claimed as executed here.
"""
from __future__ import annotations

import array
import hashlib
import json
import math
import os
import struct
from pathlib import Path

WT = Path.cwd()
OUT = WT / "reports" / "evidence" / "fix05" / "agent30"
OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(r"C:\dgps4-a30\work\a30tmp")
ORIG_LOGO = Path(r"C:\dgps4-cache\analysis\video\PUKEY_GODDESS_SHOT_TRICK\Content\Bacchus\Movie\Logo")
BUNDLE = Path(r"C:\dgps4-cache\bundle-uniform720-v2")


def sha256_file(p: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def boxes(p: Path):
    out = []
    size = os.path.getsize(p)
    with open(p, "rb") as f:
        off = 0
        while off + 8 <= size:
            f.seek(off)
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            n, typ = struct.unpack(">I4s", hdr)
            if n == 1:
                n = struct.unpack(">Q", f.read(8))[0]
            elif n == 0:
                n = size - off
            out.append((typ.decode("latin1"), off, n))
            if n < 8:
                break
            off += n
    return out


def iso_faststart(p: Path):
    bx = boxes(p)
    moov = [b for b in bx if b[0] == "moov"]
    mdat = [b for b in bx if b[0] == "mdat"]
    return {
        "top_level_boxes": [b[0] for b in bx],
        "moov_offset": moov[0][1] if moov else None,
        "mdat_offset": mdat[0][1] if mdat else None,
        "faststart_moov_before_mdat": bool(moov and mdat and moov[0][1] < mdat[0][1]),
    }


def load_pcm(p: Path):
    a = array.array("h")
    with open(p, "rb") as f:
        a.frombytes(f.read())
    return a


def pcm_compare(pa: Path, pb: Path):
    a = load_pcm(pa)
    b = load_pcm(pb)
    n = min(len(a), len(b))
    ss = ee = ab = bb = 0.0
    maxd = 0
    exact = 0
    nz = 0
    for i in range(n):
        x = a[i]
        y = b[i]
        d = x - y
        ss += x * x
        ee += d * d
        ab += x * y
        bb += y * y
        ad = abs(d)
        if ad > maxd:
            maxd = ad
        if d == 0:
            exact += 1
        if x != 0:
            nz += 1
    rms_s = math.sqrt(ss / n)
    rms_e = math.sqrt(ee / n)
    return {
        "samples_each": [len(a), len(b)],
        "frames_each": [len(a) // 2, len(b) // 2],
        "exact_samples": exact,
        "exact_samples_pct": round(100.0 * exact / n, 3),
        "nonzero_source_samples_pct": round(100.0 * nz / n, 3),
        "max_abs_diff_s16": maxd,
        "rms_signal_s16": round(rms_s, 2),
        "rms_error_s16": round(rms_e, 2),
        "snr_db": round(20.0 * math.log10(rms_s / rms_e), 2),
        "correlation": round(ab / math.sqrt(ss * bb), 6),
    }


# ---------------------------------------------------------------------------
# 1. Media parity JSON
# ---------------------------------------------------------------------------
EXPECT = {
    "orig_en": (ORIG_LOGO / "T_PRERENDER_OP_EN.mp4", "3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423", 83715183),
    "orig_jp": (ORIG_LOGO / "T_PRERENDER_OP_JP.mp4", "d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57", 83685215),
    "orig_sc": (ORIG_LOGO / "T_PRERENDER_OP_SC.mp4", "a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a", 53918832),
    "bundle_68": (BUNDLE / "movie_68.mp4", "6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05", 20567661),
    "bundle_69": (BUNDLE / "movie_69.mp4", "a72717add20866128a0219047f292f5e34e5db8504f56dc6d4716647060aa974", 20693764),
    "bundle_70": (BUNDLE / "movie_70.mp4", "bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a", 20171956),
    "bundle_60": (BUNDLE / "movie_60.mp4", "559eeef4c83c522a056c20b9fdbb8903ec073406e3c38515ba5e2598cf030100", 84073),
}
media_files = {}
for k, (p, exp_sha, exp_bytes) in EXPECT.items():
    h, n = sha256_file(p)
    assert h == exp_sha and n == exp_bytes, (k, h, n)
    media_files[k] = {
        "path": str(p),
        "bytes": n,
        "sha256": h,
        "sha256_matches_expected": True,
        "iso_bmff": iso_faststart(p),
    }

pcm_files = {}
pcm_expected = {
    "orig_en": "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
    "orig_jp": "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
    "orig_sc": "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
    "bun68": "47bc16ebf0511e97142ab8a88466c56d91244e847799e3f763ac81e30a86b815",
    "bun69": "47bc16ebf0511e97142ab8a88466c56d91244e847799e3f763ac81e30a86b815",
    "bun70": "47bc16ebf0511e97142ab8a88466c56d91244e847799e3f763ac81e30a86b815",
}
for k, exp in pcm_expected.items():
    p = TMP / f"{k}.pcm"
    h, n = sha256_file(p)
    assert h == exp, (k, h)
    pcm_files[k] = {"path": str(p), "bytes": n, "sha256": h, "decode": "ffmpeg -map 0:a:0 -f s16le -acodec pcm_s16le"}

pcm_cmp = pcm_compare(TMP / "orig_en.pcm", TMP / "bun68.pcm")

a55_summary = json.loads((WT / "reports" / "evidence" / "fix05" / "agent55" / "verification_summary.json").read_text(encoding="utf-8"))
a55_present_log = (WT / "reports" / "evidence" / "fix05" / "agent55" / "dg_ps4_boot_logo_present_tests.log").read_text(encoding="utf-8")
a55_video_log = (WT / "reports" / "evidence" / "fix05" / "agent55" / "dg_ps4_boot_logo_video_tests.log").read_text(encoding="utf-8")

action_manifest = json.loads((WT / "analysis" / "video" / "prepared_movies_manifest.json").read_text(encoding="utf-8"))
action_sha, action_bytes = sha256_file(WT / "analysis" / "video" / "prepared_movies_manifest.json")
ext_sha, ext_bytes = sha256_file(WT / "analysis" / "video" / "extracted_manifest.json")

regen_path = WT / "reports" / "evidence" / "p93" / "agent12" / "uniform720_manifest_regeneration.json"
regen = json.loads(regen_path.read_text(encoding="utf-8"))
regen_sha, regen_bytes = sha256_file(regen_path)

bundle_manifest = json.loads((BUNDLE / "manifest.json").read_text(encoding="utf-8"))
bundle_entries = {}
for e in bundle_manifest["entries"]:
    if e.get("path") in ("video/movie_60.mp4", "video/movie_68.mp4", "video/movie_69.mp4", "video/movie_70.mp4"):
        bundle_entries[e["path"]] = {
            "size": e["size"],
            "sha256": e["sha256"],
            "meta": e.get("meta"),
        }
assert len(bundle_entries) == 4

pkg_report = json.loads((WT / "reports" / "evidence" / "p93" / "release_metadata" / "package-report.json").read_text(encoding="utf-8"))
pkg_entries = {}
def walk(o):
    if isinstance(o, dict):
        p = o.get("path")
        if isinstance(p, str) and "sha256" in o and isinstance(o.get("sha256"), str):
            if p.startswith(("movies/", "video/", "assets/video/", "assets/prepared_movies_manifest", "movies/prepared_movies_manifest", "analysis/video/prepared_movies_manifest", "data/config/boot_config")):
                pkg_entries[p] = {"bytes": o.get("bytes"), "sha256": o.get("sha256")}
        for v in o.values():
            walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)
walk(pkg_report)

final_delivery = json.loads((WT / "reports" / "evidence" / "p93" / "final_delivery.json").read_text(encoding="utf-8"))
boot_cfg_path = WT / "data" / "config" / "boot_config.json"
boot_cfg = json.loads(boot_cfg_path.read_text(encoding="utf-8"))
boot_cfg_sha, boot_cfg_bytes = sha256_file(boot_cfg_path)

# Hashes computed inside the uniform720 manifest regeneration evidence.
uniform720_manifest_sha = regen["output"]["sha256"]
uniform720_manifest_bytes = regen["output"]["bytes"]

action_logos = {}
for e in action_manifest["videos"]:
    if e["index"] in (60, 68, 69, 70):
        action_logos[e["filename"]] = {
            "index": e["index"],
            "category": e["category"],
            "action": e["action"],
            "e04_action": e.get("e04_action"),
            "e04_reasons": e.get("e04_reasons"),
            "output_relpath": e["output_relpath"],
            "input": {k: e["input"].get(k) for k in ("bytes", "sha256", "width", "height", "profile", "level", "fps", "nb_frames", "duration", "video_bit_rate", "audio_bit_rate", "faststart")},
            "output": {k: e["output"].get(k) for k in ("bytes", "sha256", "width", "height", "profile", "level", "fps", "nb_frames", "duration", "video_bit_rate", "audio_bit_rate", "faststart")},
        }

media_parity = {
    "schema": "dgps4.fix05.agent30.boot-logo-media-parity/1",
    "agent": 30,
    "task": "fix05",
    "role": "helper",
    "generated_utc": "2027-01-01",
    "branch": "agent-30/help-fix05",
    "base_reviewed": {
        "ref": "origin/agent-55/help-fix05",
        "commit": "4272de7d",
        "owner_ref": "origin/agent-44/fix05",
        "owner_commit": "58eb89f8",
    },
    "how_produced": {
        "originals": "C:/dgps4-cache/original UE5 core fetched with bin/ps4-fetch.py ensure; 85 movies extracted from cooked packs and verified against committed analysis/video/extracted_manifest.json",
        "shipped_pack": "bundle-uniform720-v2 downloaded (88/88 files, 119,541,275 B) and verified against its manifest/SHA256SUMS on this RDP",
        "ffmpeg": "C:/dgps4-a30/work/par09_audprobe/ffmpeg.exe (FFmpeg 9.1-essentials gyan build; no ffprobe binary available, metadata parsed from ffmpeg -i stderr)",
        "media_hashes_recomputed_on_disk_in_this_run": True,
    },
    "media_files": media_files,
    "ffmpeg_probe_originals_vs_bundle": {
        "raw_log_committed": "reports/evidence/fix05/agent30/ffmpeg_probe_originals_vs_bundle.txt",
        "ORIG_EN": {"container_duration": "00:00:40.54", "overall_bitrate_kbps": 16519, "video": "h264 High yuv420p 1920x1080 16196 kb/s 24 fps 24 tbr 24k tbn", "audio": "aac LC 48000 Hz stereo fltp 317 kb/s", "full_decode_frames": 973, "decode_errors": 0},
        "ORIG_JP": {"container_duration": "00:00:40.54", "overall_bitrate_kbps": 16513, "video": "h264 High yuv420p 1920x1080 16190 kb/s 24 fps 24 tbr 24k tbn", "audio": "aac LC 48000 Hz stereo fltp 317 kb/s", "full_decode_frames": 973, "decode_errors": 0},
        "ORIG_SC": {"container_duration": "00:00:40.54", "overall_bitrate_kbps": 10639, "video": "h264 High yuv420p 1920x1080 10317 kb/s 24 fps 24 tbr 24k tbn", "audio": "aac LC 48000 Hz stereo fltp 317 kb/s", "full_decode_frames": 973, "decode_errors": 0},
        "BUN_68": {"container_duration": "00:00:40.54", "overall_bitrate_kbps": 4058, "video": "h264 High yuv420p 1280x720 3927 kb/s 24 fps 24 tbr 12288 tbn", "audio": "aac LC 48000 Hz stereo fltp 126 kb/s", "full_decode_frames": 973, "decode_errors": 0},
        "BUN_69": {"container_duration": "00:00:40.54", "overall_bitrate_kbps": 4083, "video": "h264 High yuv420p 1280x720 3952 kb/s 24 fps 24 tbr 12288 tbn", "audio": "aac LC 48000 Hz stereo fltp 126 kb/s", "full_decode_frames": 973, "decode_errors": 0},
        "BUN_70": {"container_duration": "00:00:40.54", "overall_bitrate_kbps": 3980, "video": "h264 High yuv420p 1280x720 3849 kb/s 24 fps 24 tbr 12288 tbn", "audio": "aac LC 48000 Hz stereo fltp 126 kb/s", "full_decode_frames": 973, "decode_errors": 0},
    },
    "pcm_compare_original_vs_shipped_bundle": {
        "method": "ffmpeg -v error -y -i <mp4> -map 0:a:0 -f s16le -acodec pcm_s16le <pcm>; independent pure-Python sample compare",
        "pcm_files": pcm_files,
        "all_three_original_logos_decode_to_identical_pcm": True,
        "all_three_bundle_logos_decode_to_identical_pcm": True,
        "EN_pair_metrics": pcm_cmp,
        "interpretation": "Same 1,946,000 stereo frames, waveform correlation 0.99514 but only 2.17% exact samples, max abs diff 15879 s16, SNR 20.13 dB: the shipped logo audio is a lossy re-encode of the original 317 kb/s AAC track at 126 kb/s, not a remux/copy. All three localized bundle logos share the same re-encoded audio track.",
    },
    "video_quality_original_vs_bundle_EN": {
        "raw_log_committed": "reports/evidence/fix05/agent30/ffmpeg_ssim_psnr.txt",
        "method": "ffmpeg -hide_banner -nostats -v info -i ORIG_EN_1080p -i bundle/movie_68.mp4 -lavfi \"[0:v]scale=1280:720:flags=bilinear[a];[a][1:v]ssim|psnr\" -f null -",
        "timebase_warning": "not matching timebases found between first input: 1/24000 and second input 1/12288, results may be incorrect (raw container timebases; both are 24 fps 973 frames)",
        "ssim": {"Y": 0.983660, "U": 0.984552, "V": 0.985331, "All": 0.984087, "All_dB": 17.982567},
        "psnr": {"y": 40.397824, "u": 46.733097, "v": 43.806223, "average": 41.468783, "min": 34.758368, "max": "inf"},
        "frames_compared": 973,
        "interpretation": "Shipped movie_68.mp4 is a real transcoded downscale of the original 1080p boot logo (not a different/placeholder animation), but it is a 1280x720 High@L4.0 ~3.9 Mbps re-encode rather than the 1920x1080 High@L4.2 ~16.2 Mbps original.",
    },
    "committed_action_policy_manifest": {
        "path": "analysis/video/prepared_movies_manifest.json",
        "bytes": action_bytes,
        "sha256": action_sha,
        "policy": action_manifest.get("policy"),
        "summary": action_manifest.get("summary"),
        "logo_and_fam_entries": action_logos,
    },
    "committed_extracted_manifest": {
        "path": "analysis/video/extracted_manifest.json",
        "bytes": ext_bytes,
        "sha256": ext_sha,
        "note": "source-of-truth original extraction manifest (85 videos)",
    },
    "uniform720_regeneration_evidence_in_repo": {
        "file": "reports/evidence/p93/agent12/uniform720_manifest_regeneration.json",
        "file_bytes": regen_bytes,
        "file_sha256": regen_sha,
        "generated_utc": regen.get("generated_utc"),
        "purpose": regen.get("purpose"),
        "output": regen.get("output"),
        "verification": regen.get("verification"),
        "semantic_invariants": regen.get("semantic_invariants"),
    },
    "shipped_bundle_v2": {
        "label": "bundle-uniform720-v2",
        "build_id": bundle_manifest.get("build_id"),
        "schema": bundle_manifest.get("schema"),
        "generated_utc": bundle_manifest.get("generated_utc"),
        "entries_count": len(bundle_manifest.get("entries", [])),
        "video_entries": bundle_entries,
    },
    "final_package_evidence_in_repo": {
        "final_delivery_subset": {k: final_delivery.get(k) for k in (
            "name", "size", "sha256", "release_tag", "source_commit",
            "embedded_elf_sha256", "embedded_elf_bytes", "embedded_eboot_sha256",
            "prepared_movies_manifest_sha256", "bundle_reference_label",
            "bundle_manifest_sha256", "generated_utc", "label")},
        "package_report_entries": pkg_entries,
        "boot_config_in_source_tree": {
            "path": "data/config/boot_config.json",
            "bytes": boot_cfg_bytes,
            "sha256": boot_cfg_sha,
            "matches_packaged_data_config_boot_config_json_sha256": pkg_entries.get("data/config/boot_config.json", {}).get("sha256") == boot_cfg_sha,
            "engine_media_notes_ps4_recommendation": boot_cfg.get("engine_media_notes", {}).get("ps4_recommendation"),
            "timing_seconds": boot_cfg.get("timing_seconds"),
            "notice_timeline_total_seconds": boot_cfg.get("notice_timeline", {}).get("total_seconds"),
            "logo_media_movies": boot_cfg.get("logo_media", {}).get("movies"),
        },
    },
    "a55_repo_evidence_not_executed_here": {
        "source": "reports/evidence/fix05/agent55/ (agent-55 RDP logs, copied in repo; NOT re-executed by agent-30)",
        "verification_summary_host_build": a55_summary.get("host_build"),
        "verification_summary_media_prepared_pack_files": a55_summary.get("media", {}).get("prepared_pack_files"),
        "verification_summary_tests": a55_summary.get("tests"),
        "verification_summary_console_pending": a55_summary.get("console_pending"),
        "dg_ps4_boot_logo_present_tests_log": a55_present_log.strip().splitlines(),
        "dg_ps4_boot_logo_video_tests_log": a55_video_log.strip().splitlines(),
    },
    "discrepancy_summary": {
        "release_payload_logos": "1280x720 High@L4.0 transcodes from bundle-uniform720-v2 manifest 370f53cf... (movie_68 20,567,661 B 6badd1ba...; movie_69 20,693,764 B a72717ad...; movie_70 20,171,956 B bf404489...), staged into the final PKG under movies/ and assets/video/.",
        "action_policy_manifest_logos": "1920x1080 High@L4.2 copies of the originals (EN 83,715,183 B 3fa30081...; JP 83,685,215 B d71372d4...; SC 53,918,832 B a9d4badb...), considered PS4-compatible as-is (copy action, no transcode reasons).",
        "boot_config_recommendation": boot_cfg.get("engine_media_notes", {}).get("ps4_recommendation"),
        "boot_config_sha_matches_packaged": pkg_entries.get("data/config/boot_config.json", {}).get("sha256") == boot_cfg_sha,
        "size_delta_if_1080p_logos_restored_bytes": (83715183 + 83685215 + 53918832) - (20567661 + 20693764 + 20171956),
        "bundle_budget_headroom_bytes": 121164769,
        "note": "Restoring the three 1080p logo copies adds 159,885,849 B vs the shipped 720p re-encodes, exceeding the reported bundle budget headroom by 38,721,080 B; a companion policy decision/repack is needed (or an explicit documented exception).",
        "tests_used": "a55 host real-logo tests copied the 1080p original to app0/movies/movie_68.mp4 and loaded the committed action-policy manifest 1df0c144...; they did not use the shipped bundle payload (uniform720 manifest 370f53cf...) nor the production movieAudioEnabled/AudioOut clock path.",
    },
}

(OUT / "boot_logo_media_parity.json").write_text(json.dumps(media_parity, indent=2) + "\n", encoding="utf-8")

# ---------------------------------------------------------------------------
# 2. Source review findings JSON with exact line quotes
# ---------------------------------------------------------------------------
def read_range(rel: str, a: int, b: int):
    lines = Path(rel).read_text(encoding="utf-8", errors="replace").splitlines()
    return {"file": rel, "range": f"L{a}-L{b}", "lines": [f"{i}: {lines[i - 1]}" for i in range(a, min(b, len(lines)) + 1)]}


quotes = {
    "boot_config_notice_and_media_notes": read_range("data/config/boot_config.json", 1, 1),  # placeholder replaced below
}
# boot_config is pretty JSON; store selected objects instead of raw line ranges.
quotes.pop("boot_config_notice_and_media_notes")
quotes["boot_config_objects"] = {
    "file": "data/config/boot_config.json",
    "timing_seconds": boot_cfg.get("timing_seconds"),
    "notice_auto_advance": boot_cfg.get("notice_auto_advance"),
    "notice_timeline": boot_cfg.get("notice_timeline"),
    "engine_media_notes": boot_cfg.get("engine_media_notes"),
    "logo_media_movies": boot_cfg.get("logo_media", {}).get("movies"),
    "logo_variant_for_language": boot_cfg.get("logo_variant_for_language"),
    "languages": [l.get("code") if isinstance(l, dict) else l for l in boot_cfg.get("languages", [])],
}
for name, rel, a, b in [
    ("ps4_entry_start_before_pump", "src/ps4_app/ps4_entry.cpp", 541, 561),
    ("ps4_entry_language_options", "src/ps4_app/ps4_entry.cpp", 59, 59),
    ("ps4_entry_launch_language", "src/ps4_app/ps4_entry.cpp", 93, 132),
    ("ps4_entry_engine_language", "src/ps4_app/ps4_entry.cpp", 443, 463),
    ("ps4_entry_shared_video_hooks", "src/ps4_app/ps4_entry.cpp", 516, 528),
    ("runtime_engine_boot_slice", "src/ps4_app/runtime_engine.cpp", 669, 715),
    ("runtime_engine_enable_audio_default", "src/ps4_app/runtime_engine.h", 193, 202),
    ("boot_logo_video_backend_start", "src/ps4_app/boot_logo_video_backend.cpp", 40, 90),
    ("boot_logo_video_backend_update", "src/ps4_app/boot_logo_video_backend.cpp", 92, 152),
    ("ps4_runtime_ports_audio_callback", "src/ps4_app/ps4_runtime_ports.cpp", 123, 162),
    ("ps4_runtime_ports_init_video", "src/ps4_app/ps4_runtime_ports.cpp", 469, 552),
    ("ps4_runtime_ports_preload_play", "src/ps4_app/ps4_runtime_ports.cpp", 947, 984),
    ("ps4_runtime_ports_tick_boot_video", "src/ps4_app/ps4_runtime_ports.cpp", 986, 1013),
    ("ps4_video_presentation_tick", "src/runtime/ps4_video_presentation.cpp", 120, 145),
    ("ps4_video_presenter_frame", "src/render/ps4/ps4_video_presenter.cpp", 455, 492),
    ("ps4_gnm_device_end_frame", "src/render/ps4/ps4_gnm_device_ps4.cpp", 718, 773),
    ("ps4_audio_clock_submit_grain", "src/video/ps4_audio_clock.cpp", 213, 270),
    ("boot_sequence_notice_update", "src/gameplay/boot_sequence.cpp", 948, 959),
    ("boot_sequence_logo_on_enter", "src/gameplay/boot_sequence.cpp", 978, 1003),
    ("boot_sequence_logo_update", "src/gameplay/boot_sequence.cpp", 1027, 1048),
    ("boot_sequence_language_initial", "src/gameplay/boot_sequence.cpp", 715, 730),
    ("boot_sequence_logo_complete_and_route", "src/gameplay/boot_sequence.cpp", 1049, 1077),
    ("boot_sequence_header_timeline_field", "src/gameplay/boot_sequence.h", 158, 172),
    ("boot_slice_notice_timeline_parse", "src/bootslice/boot_slice.cpp", 546, 582),
    ("boot_slice_language_autoconfirm", "src/bootslice/boot_slice.cpp", 2231, 2266),
    ("boot_slice_result_and_max_ticks", "src/bootslice/boot_slice.cpp", 2286, 2312),
    ("boot_slice_constants", "src/bootslice/boot_slice.h", 30, 36),
    ("video_service_preload_audio_fail_closed", "src/runtime/video_service.cpp", 487, 510),
    ("video_types_playback_defaults", "src/video/video_types.h", 93, 107),
    ("movie_audio_playback_prepare", "src/runtime/movie_audio_playback.cpp", 32, 69),
    ("mp4_movie_audio_source_open_decoder", "src/video/mp4_movie_audio_source.cpp", 67, 82),
    ("aac_decoder_stub", "src/video/aac_decoder.cpp", 470, 500),
    ("test_boot_logo_presentation_review_real_logo", "tests/ps4_app/test_boot_logo_presentation_review.cpp", 455, 535),
    ("test_boot_logo_video_real_logo", "tests/ps4_app/test_boot_logo_video.cpp", 620, 648),
]:
    quotes[name] = read_range(rel, a, b)

# Scenario A: check whether the shared preload closure exists around L516-528.
findings = [
    {
        "id": "A30-F1",
        "title": "Shipped release payload uses 720p re-encoded boot logos instead of original 1080p copies",
        "status": "CONFIRMED (artifact hashes + manifests + own FFmpeg probes)",
        "severity": "high (fidelity/policy mismatch; not a crash)",
        "subsystem": "release media payload / boot logo playback source",
        "owner_coordination": "owner a44, integrator a2, p93/p95 packaging (a51), uniform720 policy a48/a12",
        "files": [
            "analysis/video/prepared_movies_manifest.json",
            "reports/evidence/p93/agent12/uniform720_manifest_regeneration.json",
            "reports/evidence/p93/release_metadata/package-report.json",
            "reports/evidence/p93/final_delivery.json",
            "data/config/boot_config.json",
        ],
        "evidence": [
            "Final PKG c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 (2,784,952,320 B, source commit 5ad3c14a) package-report stages movies/movie_68.mp4, movies/movie_69.mp4, movies/movie_70.mp4 and assets/video/* identical to bundle-uniform720-v2: 20,567,661 B 6badd1ba..., 20,693,764 B a72717ad..., 20,171,956 B bf404489...; prepared_movies_manifest at three paths is 292,017 B sha 370f53cf... (uniform720 regeneration of agent12; 85/85 outputs are 1280x720 High@L4.0 per its evidence and all match bundle v2).",
            "The committed action-policy manifest analysis/video/prepared_movies_manifest.json (165,744 B sha 1df0c144...) has policy 'action': all three logos are action 'copy' with e04_reasons [] (1920x1080 High@L4.2 kept as-is: EN 83,715,183 B 3fa30081..., JP 83,685,215 B d71372d4..., SC 53,918,832 B a9d4badb...); summary output_resolutions 1920x1080 x18, 1280x720 x66, 1320x600 x1; output_bytes 376,766,973.",
            "Packaged data/config/boot_config.json (43,321 B sha 79292385...) is byte-identical to the source tree file (sha256 recomputed here) and explicitly recommends: 'Keep/remux 1080p H.264 High@L4.2 + AAC-LC 48 kHz stereo faststart; downscale 2560x1440 Fam clip to 1920x1080 for conservative hardware decode.' It also lists original 1080p logo hashes/sizes in logo_media.movies.",
            "Own FFmpeg 9.1 probes: originals are 1920x1080 H.264 High@L4.2 24 fps 973 frames 40.54 s, 16,196/16,190/10,317 kb/s video, AAC-LC 48 kHz stereo 317 kb/s (overall 16,519/16,513/10,639 kb/s). Bundle movie_68/69/70 are 1280x720 High 24 fps 973 frames 40.54 s, 3,927/3,952/3,849 kb/s video, AAC-LC 48 kHz stereo 126 kb/s (overall 4,058/4,083/3,980 kb/s). All six decode cleanly (0 error lines) and are faststart (moov before mdat).",
            "Own PCM comparison (all three original logo MP4s decode to the same PCM sha 4a828b2f..., all three bundle MP4s decode to the same PCM sha 47bc16eb...): 1,946,000 stereo frames each; 2.17% samples exact; max abs diff 15,879 s16; RMS signal 13,461.96 vs error 1,325.72; SNR 20.13 dB; correlation 0.99514 -> lossy re-encode of the audio at 126 kb/s (vs 317 kb/s original), not a copy/remux.",
            "Own video quality check (orig EN scaled bilinear 1280x720 vs bundle movie_68): SSIM All 0.984087 (Y 0.983660), PSNR avg 41.468783 dB min 34.758368 dB over 973 frames (ffmpeg warns of container timebase difference 1/24000 vs 1/12288) -> real content, genuinely transcoded.",
            "Size impact if 1080p copies are restored: originals total 221,319,230 B vs bundle 720p total 61,433,381 B = +159,885,849 B, while package-report bundle budget headroom is 121,164,769 B (bundle_total_bytes 2,563,189,791 / budget 2,684,354,560) -> over budget by 38,721,080 B unless repacked or a documented exception is approved.",
        ],
        "impact": "On PS4 the boot logo plays a 720p ~3.9 Mbps 126 kb/s-audio re-encode instead of the original 1080p High@L4.2 ~10-16 Mbps 317 kb/s asset, contradicting both the committed action-policy manifest and the packaged boot_config recommendation. Visual/audio fidelity is degraded (SSIM ~0.984 / audio SNR ~20 dB vs original), and release metadata disagrees with the manifest that policy/tests reference. The final PKG already ships this payload.",
        "recommended_fix": "Choose one and record it in release evidence: (a) restore the three 1080p logo copies in the prepared pack/manifest (requires repack/budget decision for +159,885,849 B; budget headroom is 121,164,769 B) and regenerate package-report/final delivery metadata; or (b) explicitly adopt uniform720 for logos too, updating the action-policy manifest/boot_config recommendation and documenting the fidelity delta. In both cases update tests to read the shipped manifest/payload (see A30-F2).",
        "source_quotes": ["boot_config_objects"],
    },
    {
        "id": "A30-F2",
        "title": "a55 real-logo host tests do not exercise the shipped 720p payload nor the production movieAudioEnabled/Ps4AudioOutClock path",
        "status": "CONFIRMED (test source + a55 logs/summary in repo)",
        "severity": "medium-high (verification gap / stale test assumption)",
        "subsystem": "fix05 host test coverage for boot logo presentation and A/V sync",
        "owner_coordination": "a55 (branch owner), a33 (boot-logo presentation test author), a43 (movie audio playback), a48 (A/V clock parity)",
        "files": [
            "tests/ps4_app/test_boot_logo_presentation_review.cpp",
            "tests/ps4_app/test_boot_logo_video.cpp",
            "reports/evidence/fix05/agent55/verification_summary.json",
            "reports/evidence/fix05/agent55/dg_ps4_boot_logo_present_tests.log",
            "reports/evidence/fix05/agent55/dg_ps4_boot_logo_video_tests.log",
        ],
        "evidence": [
            "test_boot_logo_presentation_review.cpp L456-471: findRealLogoPath() locates the ORIGINAL 1080p logo (default C:/dgps4-cache/.../T_PRERENDER_OP_EN.mp4) and copies it into app0/movies/movie_68.mp4; it never reads bundle-uniform720-v2/movie_68.mp4.",
            "Same test L477-495 builds a standalone makePs4VideoServiceConfig service without setting service_cfg.movieAudioEnabled = true, and loads committed action-policy manifest analysis/video/prepared_movies_manifest.json (sha 1df0c144...), not the shipped uniform720 manifest (370f53cf...). Its comment L482-485 says Ps4AudioOutClock has no submitGrain() until audio is wired and VideoPlayer falls back to wall time, which is stale relative to production ps4_runtime_ports.cpp L483/L497-503 and the audio callback L134-162 that calls mixMovieAudio -> MovieAudioGrainFeeder -> Ps4AudioOutClock::submitGrain.",
            "test_boot_logo_video.cpp L626-641 also copies the 1080p original into movie_68 and sets cfg.audioSync = AudioSyncMode::None; it covers OpenH264 decode/present only, not audio sync.",
            "a55 verification_summary.json records dg_runtime_tests prepared_manifest_sha256 1df0c144... and prepared_pack_files.movie_68.mp4 = 20,567,661 B sha 6badd1ba... (the shipped 720p bundle file), while its real-logo test logs report video=1920x1080 frames=973 and boot_ticks=2482 uploads=962 presents=2433 movie_draws=2433 movie_skips=0 service_dropped=11 service_last_frame=972 wall_updates=2402 audio_updates=31 fallback_updates=0 ends=1 elapsed_ms=36403.",
            "Production PS4 config default enable_audio=true (runtime_engine.h L198; Ps4RuntimeConfig enable_audio=true) sets video_config.movieAudioEnabled=true (ps4_runtime_ports.cpp L483) and hands &video->movieAudio() to the AudioOut callback (L497-503); VideoService then fail-closes preload if movieAudio_.prepare fails (video_service.cpp L501-509). No host log in a55 evidence runs that exact path (test comment even asserts it is unwired).",
        ],
        "impact": "The 'PASS' logs prove the boot slice + presenter work with the 1080p original on wall clock, but do not validate the payload that actually ships in the PKG (720p re-encodes via uniform720 manifest) nor the production audio-mastered pacing path. Regressions in either would pass a55's host suite. a55's console_pending honestly lists Orbis/AAC/console as PENDING, but the host test claims/comment are misleading for reviewers.",
        "recommended_fix": "Add a host test that stages bundle-v2 movie_68/69/70.mp4 + uniform720 manifest (370f53cf...) into app0 and asserts boot-logo decode/present; add a test that enables movieAudioEnabled=true with a simulated 256-frame grain feeder (or AudioOut callback harness) driving Ps4AudioOutClock to cover audio-mastered pacing, stall fallback, and stop-on-ended; fix the stale L482-485 comment.",
        "source_quotes": ["test_boot_logo_presentation_review_real_logo", "test_boot_logo_video_real_logo", "ps4_runtime_ports_init_video", "ps4_runtime_ports_audio_callback"],
    },
    {
        "id": "A30-F3",
        "title": "Notice phase auto-advances after 0.75 s synthetic hold, ignores confirmed 5.5 s notice_timeline and never plays the Fam clip",
        "status": "CONFIRMED (source + packaged config); console-rendered appearance PENDING",
        "severity": "high (boot timing/content parity mismatch)",
        "subsystem": "boot Notice phase / notice_timeline / Fam clip",
        "owner_coordination": "a19 owns full Notice-phase clip parity (per task split); owner a44/a55 integrate",
        "files": [
            "data/config/boot_config.json",
            "src/gameplay/boot_sequence.cpp",
            "src/gameplay/boot_sequence.h",
            "src/bootslice/boot_slice.cpp",
        ],
        "evidence": [
            "Packaged boot_config.json (sha 79292385...) has notice_auto_advance=true, timing_seconds.hold_seconds=0.75, and a confirmed notice_timeline: total_seconds=5.5 (fade_in 0.5 + hold 4.5 + fade_out 0.5), ticks_per_second 60000, playback_range_end_exclusive_ticks 330001, display_rate '20/1', fam_clip 'T_FAM_STANDBY_A_TYPEC_07' fam_clip_seconds 1.0, source 'WB_Boot Start_INST export 41', widgets AA_logo (MP_Logo_Video_Mat), Attention, Fam (MI_Boot_Fam_ChromaKey), SkipButton.",
            "boot_slice.cpp L546-580 parses and validates notice_timeline into cfg.confirmed_notice_timeline (BootNoticeTimelineEvidence, boot_sequence.h L168). Grep across src: confirmed_notice_timeline appears only in boot_slice.cpp:580 and boot_sequence.h:168; notice_timeline parsing only; 'T_FAM_STANDBY' has 0 hits in src; fam_clip only as parsed numeric field (boot_slice.cpp L553/566, boot_sequence.h L106).",
            "NoticeState::update (boot_sequence.cpp L948-959) gates only on (notice_auto_advance ? timing.hold_seconds : timing.timeout_seconds) = 0.75 s and immediately requests Logo; it never reads confirmed_notice_timeline, never requests the Fam clip (movie_60), never draws Notice widgets.",
            "During the synchronous boot slice (engine.start -> run_boot_to_title -> run_boot_slice) the only frame presentation call is the logo backend tick inside LogoState -> BootLogoVideoBackend::update -> tickBootVideo; NoticeState makes no presentation call and the boot loop does not render UI. So no GNM frame is flipped for Notice and the logo starts ~0.75 s (+ Checks/LanguageSelect ticks) after boot instead of ~5.5 s.",
            "Fam clip asset exists in both manifests: action policy movie_60 output 1280x720 High@L4.0 84,073 B sha 559eeef4... (from 2560x1440 Main@L5.0 445,146 B b57ec5a2...); bundle-v2 video/movie_60.mp4 84,073 B sha 559eeef4... meta 1280x720 1000 ms 24 fps has_audio true; but it is never preloaded/played in src (no call site).",
        ],
        "impact": "Boot differs from the original WB_Boot notice flow by ~4.75 s and omits the notice/fam-clip presentation entirely; the boot logo starts ~0.75 s after boot begins. The logo duration itself (~40.54 s, 973 frames) is preserved. a19's Notice parity work must resolve this; boot-logo timing evidence must be re-baselined once Notice is wired.",
        "recommended_fix": "Drive NoticeState from confirmed_notice_timeline (fade_in 0.5 / hold 4.5 / fade_out 0.5 = 5.5 s) and play the 1.0 s Fam clip (movie_60 / T_FAM_STANDBY_A_TYPEC_07) with notice widgets; because the boot slice is currently synchronous and only presents via the logo backend, add a boot-phase presentation path (or make boot flow yield to the main loop) so Notice frames actually render before the logo; coordinate with a19 to avoid duplicate work.",
        "source_quotes": ["boot_config_objects", "boot_sequence_notice_update", "boot_slice_notice_timeline_parse", "boot_sequence_header_timeline_field"],
    },
    {
        "id": "A30-F4",
        "title": "Synchronous boot slice inside engine.start() auto-confirms LanguageSelect and defaults to 'en' (no console system-language query); first interactive frame is Title, no skip input",
        "status": "CONFIRMED (source); PS4 runtime behavior PENDING console",
        "severity": "high (first-run flow/UI/localization parity mismatch)",
        "subsystem": "boot flow entry, language selection, boot-phase presentation/input",
        "owner_coordination": "owner a44/a55; a19 (boot UI); a48 (pacing); PS4 platform language query owner (a2/a54?)",
        "files": [
            "src/ps4_app/ps4_entry.cpp",
            "src/ps4_app/runtime_engine.cpp",
            "src/bootslice/boot_slice.cpp",
            "src/gameplay/boot_sequence.cpp",
            "src/render/ps4/ps4_gnm_device_ps4.cpp",
            "src/render/ps4/ps4_video_presenter.cpp",
        ],
        "evidence": [
            "ps4_entry.cpp L542 calls engine.start() (which runs run_boot_to_title -> run_boot_slice synchronously, runtime_engine.cpp L669-715) before facade.pump() at L561; engine_config.language/system_language come from launch.language (L448-449), default kDefaultLanguage 'en' (L59/L99) parsed only from --language (L126-127).",
            "runtime_engine.cpp never sets options.select_language; boot_slice.cpp L2241-2260 computes target_index = -1 when options.select_language is empty and on the first tick in LanguageSelect pushes kConfirm immediately (target_index < 0 || selected == target_index). system_language seeds the initial selection (boot_slice.cpp L2074 -> BootContext.system_language_code; boot_sequence.cpp L721 language_index_in(config.languages, system_language_code) where en is index 0), so first run confirms 'en' (or the CLI --language value) without user input.",
            "No PS4/OpenOrbis system-language query exists in src: grep for GetSystemLanguage|sceSystemServiceGet|SystemLanguage across src finds only a comment in src/platform/window_ps4.cpp:17 about sceSystemServiceGetStatus. Active language therefore cannot follow the console system language.",
            "boot_config.json lists 15 languages and logo_variant_for_language (en->EN, ja->JP, zh-Hans->SC, all others->EN); LogoState::on_enter (boot_sequence.cpp L991-994) picks logo_variant_for_language(active_language_code) and logo_uri_for(...), so localization works only when --language is passed; default console boot always plays the EN logo.",
            "Because the slice runs before pump(), no input events reach LogoState: its skip handling (boot_sequence.cpp L1005-1025, min_input_seconds 0.5) is unreachable during boot; SkipButton widget from notice_timeline is never drawn. First pumped frame is Title with has_played_boot_flow=true.",
            "GNM pacing: each tickBootVideo -> Ps4VideoPresentation::tick -> Ps4VideoPresenter::present -> renderer beginFrame/drawRect(movie) (ps4_video_presenter.cpp L455-492) -> GNM endFrame (ps4_gnm_device_ps4.cpp L718-773) submits a VSYNC flip and waits on videoout_wait_flip when flip_state_.needs_flip_wait(); boot slice steps at fixed 1/60 (boot_slice.h L32) with max_ticks 12000 (L33). a55's host real-logo log reports boot_ticks=2482, ~41.37 s at 1/60, consistent with ~0.75 s notice + language/checks + 40.54 s logo. On console the synchronous engine.start() therefore blocks ~41 s presenting logo frames before the main loop and Title UI run (exact console wall time PENDING hardware measurement).",
        ],
        "impact": "First-run port flow skips WB_LanguageSelect, always uses EN on console regardless of PS4 system language, and blocks the main loop/input for the boot logo duration; no Notice UI, LanguageSelect, Loading screen, or SkipButton is ever visible; UI overlay is empty for all boot presentations (tickBootVideo passes an empty overlay callback, ps4_runtime_ports.cpp L997-1004). This is a major boot-parity gap even though the localized logo assets exist.",
        "recommended_fix": "Query the PS4 system language (sceSystemServiceGetSystemLanguage or equivalent OpenOrbis API) and seed system_language; present LanguageSelect as a real screen (or, at minimum, don't silently auto-confirm on first tick); move boot flow out of the blocking engine.start() path or pump input/overlay while booting so Notice/LanguageSelect/logo can render with UI and accept Skip; add host tests for first-run (no save) language selection and skip.",
        "source_quotes": ["ps4_entry_start_before_pump", "ps4_entry_engine_language", "ps4_entry_launch_language", "runtime_engine_boot_slice", "boot_slice_language_autoconfirm", "boot_sequence_language_initial", "boot_sequence_logo_on_enter", "boot_sequence_logo_complete_and_route", "ps4_runtime_ports_tick_boot_video", "ps4_video_presenter_frame", "ps4_gnm_device_end_frame"],
    },
    {
        "id": "A30-F5",
        "title": "LogoState::update has no elapsed/fallback timeout; only relies on media backend status",
        "status": "CONFIRMED latent (source)",
        "severity": "medium (latent hang/timeout risk)",
        "subsystem": "boot Logo phase completion guard",
        "owner_coordination": "a55/a44",
        "files": ["src/gameplay/boot_sequence.cpp", "src/bootslice/boot_slice.h"],
        "evidence": [
            "boot_sequence.cpp L1027-1048: LogoState::update increments phase_elapsed and calls media->update(dt); it reacts only to Failed (fail), Stopped (fail), Finished (complete). There is no comparison of phase_elapsed against the fallback duration (timing.logo_fallback_duration_seconds=40.541667 passed into media->play at L994-995) and no timeout branch.",
            "If the backend never returns Finished/Failed, the boot slice runs to max_ticks=12000 (boot_slice.h L33; 200 s at 1/60) and fails with 'max ticks exceeded without reaching title' (boot_slice.cpp L2295). VideoService wall-clock fallback after audioStallTimeoutSeconds=0.5 s (video_types.h L104) and GNM flip wait timeout 500 ms mitigate common stalls, so this is latent rather than currently observed.",
        ],
        "impact": "A stalled/ended-less presenter or decoder that keeps returning Ok without reaching Ended can stall boot for up to 200 s before failing; the declared 40.541667 s fallback is not enforced by the state machine.",
        "recommended_fix": "Add an elapsed guard in LogoState::update (e.g., complete_and_route once phase_elapsed >= logo_fallback_duration_seconds + small margin when status is neither Failed nor Finished) with a regression test using a stuck media backend.",
        "source_quotes": ["boot_sequence_logo_on_enter", "boot_sequence_logo_update", "boot_slice_constants", "boot_slice_result_and_max_ticks"],
    },
    {
        "id": "A30-F6",
        "title": "VideoServiceBootLogoBackend::start ignores PlaybackOptions.loopCount on the production preload_ path",
        "status": "CONFIRMED latent (source; current default loopCount is also 0)",
        "severity": "low (latent)",
        "subsystem": "boot logo backend options plumbing",
        "owner_coordination": "a33/a55/a44",
        "files": ["src/ps4_app/boot_logo_video_backend.cpp", "src/ps4_app/ps4_runtime_ports.cpp", "src/runtime/ps4_video_presentation.cpp", "src/video/video_types.h"],
        "evidence": [
            "boot_logo_video_backend.cpp L60-68 constructs PlaybackOptions options with loopCount=0, but when preload_ is set (production RuntimeEngine passes shared_video_preload, runtime_engine.cpp L691-697) it calls preload_(key, &preload_error) without options; ps4_runtime_ports.cpp L947-959 -> Ps4VideoPresentation::preload(key,error) -> VideoService::preload(key,error) default options (loopCount=0, playbackRate=1.0, audioStallTimeoutSeconds=0.5 in video_types.h L97-104). Latent because the default loopCount is already 0; only a future non-default option would silently diverge between the fake-service path and the production path.",
        ],
        "impact": "No current behavior difference by default; options parity gap between VideoServiceBootLogoBackend::start's two paths can mask future option changes.",
        "recommended_fix": "Extend PreloadFn to accept PlaybackOptions (or add a preload overload) and forward options on both paths; add a test asserting loopCount/options forwarding.",
        "source_quotes": ["boot_logo_video_backend_start", "ps4_runtime_ports_preload_play", "video_types_playback_defaults"],
    },
    {
        "id": "A30-F7",
        "title": "Ps4AudioOutClock advances its media timeline at grain-submit time with no device-latency compensation (console pacing skew hypothesis)",
        "status": "HYPOTHESIS (console measurement PENDING)",
        "severity": "medium-uncertain",
        "subsystem": "PS4 audio-mastered video pacing / boot logo audio sync",
        "owner_coordination": "a48 (A/V clock parity), a43/a55 (movie audio), a2 (Orbis)",
        "files": [
            "src/video/ps4_audio_clock.cpp",
            "src/runtime/movie_audio_playback.cpp",
            "src/audio/ps4_audio_out_backend.hpp",
            "src/runtime/video_service.cpp",
            "src/video/video_player.cpp",
        ],
        "evidence": [
            "ps4_audio_clock.cpp L213-270 submitGrain() increments hardwareFrames_ by frames immediately when available && playing (no notion of device queue latency), and mediaTimeSeconds derives from hardwareFrames_/sampleRate (+ optional avSyncOffsetMs, default 0 per summary review).",
            "Production audio callback ps4_runtime_ports.cpp L134-162 calls mixMovieAudio in 256-frame grains; Ps4AudioOut block sizes are 256..2048 step 256 with default blockFrames 1024 (~21.3 ms at 48 kHz) per summary review of ps4_audio_out_backend.hpp L37-43/audio_types.hpp. Submitted grains are mixed into an AudioOut block and become audible only after the device buffer queue drains, so the clock can lead audible playback by up to roughly the AudioOut queue/buffer depth.",
            "VideoPlayer uses the audio clock as master while available && playing and falls back to wall time after AudioStallTimeoutSeconds=0.5 s (video_types.h L104); a55's host real-logo log shows wall_updates=2402, audio_updates=31, service_dropped=11 in the standalone service test where the clock is not fed.",
            "No PS4 console measurement exists yet for audible-vs-video skew during the boot logo; a55 console_pending lists Orbis/AAC/console AudioOut playback as PENDING.",
        ],
        "impact": "If the queue latency is not compensated, audio-mastered boot-logo video frames may be paced slightly ahead of the audible soundtrack (tens of ms, worse if blockFrames is 1024/2048) and end-of-logo handling may complete early relative to audible tail. Not proven on hardware.",
        "recommended_fix": "On PS4, instrument Ps4AudioOutClock::mediaTimeSeconds and AudioOut submissions (buffer queue frames) to measure audible skew during the boot logo; consider compensating hardwareFrames_ by the AudioOut queue depth or setting avSyncOffsetMs, or prefer the smaller 256-frame block size; verify end-of-stream tail audibility.",
        "source_quotes": ["ps4_audio_clock_submit_grain", "ps4_runtime_ports_audio_callback"],
    },
    {
        "id": "A30-F8",
        "title": "Boot logo preload fail-closes without AAC enabled in the production PS4 build scripts; a55 base lacks the a50 FDK-AAC Orbis closure",
        "status": "CONFIRMED (source/build scripts at base); fix available on agent-50/help-fix05 @ 9bf32356; console runtime PENDING",
        "severity": "high for console boot (blocking if built without a50+a53)",
        "subsystem": "PS4 Orbis build closure for movie audio decode used by the boot logo path",
        "owner_coordination": "a50 (AAC closure, branch exists), a53 (OpenH264 closure), a2/a55 integration",
        "files": [
            "src/ps4_app/ps4_runtime_ports.cpp",
            "src/runtime/video_service.cpp",
            "src/runtime/movie_audio_playback.cpp",
            "src/video/mp4_movie_audio_source.cpp",
            "src/video/aac_decoder.cpp",
            "scripts/ps4/ci/build-ps4-runtime.sh",
            "scripts/ps4/ci/build-ps4-full-package.sh",
            ".github/workflows/build-ps4.yml",
        ],
        "evidence": [
            "On the PS4 presenter path ps4_runtime_ports.cpp L483 sets video_config.movieAudioEnabled = impl_->config.enable_audio (default true: runtime_engine.h L198 enable_audio=true; Ps4RuntimeConfig enable_audio=true) and L497-503 registers &video->movieAudio() with the AudioOut callback.",
            "VideoService::preloadImpl fail-closes when a manifest audio-bearing movie cannot be prepared: video_service.cpp L501-509 fail('video preload failed: ...') if movieAudio_.prepare fails; movie_audio_playback.cpp L32-53 opens the MP4 then source_.open(demux_); mp4_movie_audio_source.cpp L78-81 calls decoder_.open(audioSpecificConfig) and fails with 'movie audio: ' + decoderError.",
            "aac_decoder.cpp L470-497: when DG_VIDEO_ENABLE_AAC is not defined, aacDecoderCompiled() returns false and AacDecoder::open fails with 'AAC: decoder is not compiled in this build (configure with -DDG_VIDEO_ENABLE_AAC=ON)'. Because the boot logo movie_68/69/70 all have AAC tracks (manifest has_audio true, 317/126 kb/s), an ELF built without DG_VIDEO_ENABLE_AAC=ON would fail boot at logo preload, not merely play silently.",
            "Grep on base 4272de7d: scripts/ps4/ci/build-ps4-runtime.sh, scripts/ps4/ci/build-ps4-full-package.sh and .github/workflows/build-ps4.yml contain zero matches for AAC|aac|FDK|fdk (NO_AAC_MATCHES). origin/main tree also has no AAC refs in build-ps4-runtime.sh. agent-50/help-fix05 @ 9bf32356 adds and validates the FDK-AAC v2.0.3 Orbis closure (builds libdg_aac_orbis.a, links with DG_VIDEO_ENABLE_AAC=ON, ELF dc597d9a..., negative test rejects DG_VIDEO_ENABLE_AAC=OFF); it is not merged into origin/main nor present on a55's 4272de7d.",
            "The currently uploaded final PKG c1d9a22a (source 5ad3c14a, ELF a1b86d9f) predates fix05; agent-27 audit reports the ELF has no OpenH264 decoder entrypoint and embeds the null decode-hook error path (decoder_hook_linked=false, gap_observed=true). fix05 integration (a53 OpenH264 + a50 AAC + a55/a43 runtime) must supersede that ELF for the boot logo to decode at all.",
        ],
        "impact": "Any PS4 ELF built from the a55 branch without the a50+a53 closures cannot play the boot logo (video decode null hook; audio preload fails closed under movieAudioEnabled=true). The host PASS logs do not compile or link the PS4-only TU ps4_runtime_ports.cpp nor the Orbis closures. This is the top console-blocking risk for the boot-logo slice.",
        "recommended_fix": "Integrate agent-50/help-fix05 (9bf32356) and agent-53/help-fix05 (6608c5b2) with owner+a55 into the final candidate; rebuild the Orbis ELF with DG_VIDEO_ENABLE_OPENH264=ON + DG_VIDEO_ENABLE_AAC=ON + DG_RENDER_PS4_GNM=ON, verify ELF symbols (WelsCreateDecoder, aacDecoder_Open/DecodeFrame) and markers, then run the on-console boot logo test and record it before claiming fix05 closed.",
        "source_quotes": ["ps4_runtime_ports_init_video", "video_service_preload_audio_fail_closed", "movie_audio_playback_prepare", "mp4_movie_audio_source_open_decoder", "aac_decoder_stub", "runtime_engine_enable_audio_default"],
    },
]

findings_doc = {
    "schema": "dgps4.fix05.agent30.source-review/1",
    "agent": 30,
    "task": "fix05",
    "role": "helper",
    "branch": "agent-30/help-fix05",
    "date_utc": "2027-01-01",
    "base_reviewed": {
        "ref": "origin/agent-55/help-fix05",
        "commit": "4272de7d",
        "worktree": "C:/dgps4-a30/work/wt_fix05",
        "clean_before_report": True,
    },
    "method": "Static source audit of the exact base commit (line quotes pulled directly from the worktree files) cross-checked against packaged boot_config.json, committed manifests, final package metadata, a55 repo logs (external, labelled), and own FFmpeg 9.1 media probes.",
    "status_legend": {
        "CONFIRMED": "Observed in source/artifacts on disk in this session (quotes/hashes included).",
        "HYPOTHESIS": "Plausible from source but not measured; needs PS4 console instrumentation.",
        "PENDING": "Requires PS4 hardware/Orbis build; not claimed as verified.",
    },
    "findings": findings,
    "source_quotes": quotes,
    "console_pending": [
        "PS4/Orbis ELF build of the integrated fix05 candidate with OpenH264 + FDK-AAC + GNM and on-console boot logo run (decode, present, audible audio, exact duration/pacing).",
        "Observed first-frame/Title timing and absence of Notice/LanguageSelect/Loading/Skip on console (expected from source analysis, not yet measured on hardware).",
        "Audible audio vs presented video skew during the boot logo (A30-F7).",
        "PS4 system-language query behaviour and localized logo selection (ja/zh-Hans) on console (A30-F4).",
    ],
    "attribution": {
        "agent_30_own_execution_here": [
            "Originals extraction verification and bundle-uniform720-v2 download/verification (this RDP)",
            "FFmpeg 9.1 probes, full decodes, PCM decode/compare, SSIM/PSNR, ISO-BMFF faststart box parsing",
            "On-disk sha256 recomputation of original/bundle logos, manifests, boot_config, package-report entries",
            "Static source audit line quotes at 4272de7d",
        ],
        "copied_from_repo_not_reexecuted_here": [
            "reports/evidence/fix05/agent55/* host test logs and verification_summary.json (agent-55's RDP)",
            "reports/evidence/p93/agent12/uniform720_manifest_regeneration.json and package-report.json/final_delivery.json (p93 agents)",
            "reports/evidence/p93/agent27/candidate_audit_a44_c1d9a22a.json (agent-27)",
        ],
    },
}

(OUT / "source_review_findings.json").write_text(json.dumps(findings_doc, indent=2) + "\n", encoding="utf-8")

# ---------------------------------------------------------------------------
# 3. Raw logs copied into evidence dir
# ---------------------------------------------------------------------------
for src, dst in [
    (TMP / "ffmpeg_probe_all.log", OUT / "ffmpeg_probe_originals_vs_bundle.txt"),
    (TMP / "ffmpeg_ssim_psnr.txt", OUT / "ffmpeg_ssim_psnr.txt"),
]:
    dst.write_text(src.read_text(encoding="utf-8-sig"), encoding="utf-8")

print("wrote:", sorted(p.name for p in OUT.iterdir()))
print("pcm_cmp:", json.dumps(pcm_cmp))
print("uniform720 manifest sha:", uniform720_manifest_sha, uniform720_manifest_bytes)
