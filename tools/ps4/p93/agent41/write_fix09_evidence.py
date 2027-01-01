#!/usr/bin/env python3
"""Derive the compact fix09 (boot logo / movie layout) evidence file from the
agent-41 P93-25 final-package audit JSON.

Reads  reports/evidence/p93/agent41/agent41_p93_final_audit.json
Writes reports/evidence/fix09/agent41/boot_logo_parity_agent41.json

Pure standard library; deterministic apart from the source audit timestamp it
carries forward.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

SCHEMA = "dgps4.fix09.agent41.boot-logo-parity/1"

SOURCE_CITATIONS = [
    {
        "file": "src/gameplay/boot_sequence.cpp",
        "lines": "132-143",
        "symbol": "logo_variant_for_language",
        "finding": "exact case-insensitive 'ja' -> JP, 'zh-Hans' -> SC, else EN; "
                   "does not implement the original GetLocalizedLogoMovie prefix rule",
    },
    {
        "file": "src/bootslice/boot_slice.cpp",
        "lines": "1240-1244",
        "symbol": "ConvertedBootMediaPlayer metadata",
        "finding": "info.payload_present = false; metadata verified from video_inventory.json "
                   "+ boot_config.json only",
    },
    {
        "file": "src/bootslice/boot_slice.cpp",
        "lines": "1295-1339",
        "symbol": "ConvertedBootMediaPlayer::play",
        "finding": "matches URI against the 3 metadata entries and starts an elapsed timer; "
                   "never opens or decodes an MP4",
    },
    {
        "file": "src/runtime/app_assets.cpp",
        "lines": "126",
        "symbol": "mount options",
        "finding": "options.validate_loose_on_mount = true, so the 85 bundle-manifest loose "
                   "entries video/movie_XX.mp4 force /app0/assets/video to stay present",
    },
    {
        "file": "src/runtime/video_service.cpp",
        "lines": "318-322",
        "symbol": "PS4 video preload",
        "finding": "createPs4VideoDecodeHook() returns null in the shipped build -> "
                   "'video preload failed: PS4 decode hook factory returned null'",
    },
]


def main() -> int:
    repo = Path(__file__).resolve().parents[4]
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit", type=Path,
                    default=repo / "reports/evidence/p93/agent41/agent41_p93_final_audit.json")
    ap.add_argument("--out", type=Path,
                    default=repo / "reports/evidence/fix09/agent41/boot_logo_parity_agent41.json")
    args = ap.parse_args()

    raw = args.audit.read_bytes()
    d = json.loads(raw.decode("utf-8"))
    obs = d["observed"]
    par = [c for c in d["checks"] if c["group"] == "fix09_parity"]
    notes = [c for c in d["checks"] if c["group"] == "evidence_notes"]
    elf_tokens = obs["elf"]["token_counts"]
    eboot_tokens = obs["eboot"]["token_counts"]
    boot = obs["fix09_package_evidence"]["boot_logo"]
    layout = obs["fix09_package_evidence"]["movies_layout"]

    out = {
        "schema": SCHEMA,
        "derived_from": {
            "audit_json": "reports/evidence/p93/agent41/agent41_p93_final_audit.json",
            "audit_json_sha256": hashlib.sha256(raw).hexdigest(),
            "audit_json_bytes": len(raw),
            "audit_generated_utc": d.get("generated_utc"),
            "audit_verdict": d.get("verdict"),
            "audit_fix09_parity_verdict": d.get("fix09_parity_verdict"),
        },
        "package": obs["package"],
        "fix09_parity_checks": [
            {"name": c["name"], "ok": c["ok"], "detail": c["detail"]} for c in par
        ],
        "evidence_notes": [
            {"name": c["name"], "ok": c["ok"], "detail": c["detail"]} for c in notes
        ],
        "movies_layout": layout,
        "boot_logo": {
            "original_rule": d["observed"]["logo_language_matrix"]["original_rule"],
            "port_source_rule": d["observed"]["logo_language_matrix"]["port_source_rule"],
            "language_matrix": d["observed"]["logo_language_matrix"]["matrix"],
            "mismatch_codes": d["observed"]["logo_language_matrix"]["mismatch_codes"],
            "original_logos": boot["original_logos"],
            "port_logos": boot["port_logos"],
            "boot_config": boot["boot_config"],
        },
        "original_logo_selector": obs["original_logo_selector"],
        "decoder_evidence": {
            "elf": {k: v for k, v in elf_tokens.items()
                    if any(s in k for s in ("decode hook", "OPENH264", "FFMPEG", "Wels",
                                            "OpenH264", "FFmpeg", "avcodec", "avformat",
                                            "no software decoder", "/app0/movies",
                                            "/app0/assets/video", "prepared_movies_manifest"))},
            "eboot_embedded_host_path": obs["eboot"]["host_paths"],
            "eboot_embedded_host_path_offset": hex(obs["eboot"]["embedded_build_path_offset"]),
            "elf_host_paths": obs["elf"]["host_paths"],
            "elf_source_paths": obs["elf"]["source_paths_found"],
        },
        "source_citations": SOURCE_CITATIONS,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {args.out} ({args.out.stat().st_size} B) "
          f"parity_failed={sum(1 for c in par if not c['ok'])}/{len(par)} "
          f"mismatch_codes={len(out['boot_logo']['mismatch_codes'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
