#!/usr/bin/env python3
"""Assemble par10 evidence into repo/reports/evidence/par10 and write pins.json."""
import datetime
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(r"C:\dgps4-a53")
WT = ROOT / "work" / "wt_p95"
P = ROOT / "work" / "par10"
REPO = ROOT / "repo"
EV = REPO / "reports" / "evidence" / "par10"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fmeta(path, label=None):
    return {"label": label or str(path), "bytes": os.path.getsize(path), "sha256": sha256_file(path)}


def git_repo(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, encoding="utf-8").stdout.strip()


def git_wt(*args):
    return subprocess.run(["git", "-C", str(WT), *args], capture_output=True, text=True, encoding="utf-8").stdout.strip()


if EV.exists():
    shutil.rmtree(EV)
(EV / "scripts").mkdir(parents=True)

copies = [
    (P / "p10a_audit.json", "p10a_audit.json"),
    (P / "p10a_summary_extract.txt", "p10a_summary_extract.txt"),
    (P / "p10cd_audit.json", "p10cd_audit.json"),
    (P / "p10b_host_av.txt", "p10b_host_av.txt"),
    (P / "build_audio_packs.json", "build_audio_packs.json"),
    (P / "convert_audio_regen.json", "convert_audio_regen.json"),
    (P / "pipeline_outputs.txt", "pipeline_outputs.txt"),
    (P / "test_outputs.txt", "test_outputs.txt"),
    (P / "verify_audio_stats.txt", "verify_audio_stats.txt"),
    (P / "p20_summary_rerun.json", "p20_summary_rerun.json"),
    (P / "p20_check_golden_rerun.json", "p20_check_golden_rerun.json"),
    (P / "p20_trace_rerun.jsonl", "p20_trace_rerun.jsonl"),
    (P / "audit_p10a.py", "scripts/audit_p10a.py"),
    (P / "audit_p10cd.py", "scripts/audit_p10cd.py"),
    (P / "assemble_evidence.py", "scripts/assemble_evidence.py"),
]
evidence_files = []
for src, rel in copies:
    dst = EV / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    evidence_files.append({"path": "reports/evidence/par10/" + rel, "bytes": dst.stat().st_size,
                           "sha256": sha256_file(dst)})

# helper refs truth
helpers = []
for ref, agent in [("refs/remotes/origin/helpers/par10/agent-15", 15),
                   ("refs/remotes/origin/helpers/par10/agent-49", 49)]:
    tip = git_repo("rev-parse", ref)
    msg = git_repo("log", "-1", "--format=%B", ref)
    tree = git_repo("ls-tree", "-r", "--name-only", ref)
    reports = [line for line in tree.splitlines() if line.startswith("reports/helpers/") and "par10" in line]
    helpers.append({"ref": f"origin/helpers/par10/agent-{agent}", "tip": tip, "message": msg.strip(),
                    "par10_report_files": reports})

candidate_files = [
    "analysis/bundle/manifest.json",
    "analysis/audio/audio_fragment.json",
    "analysis/audio/audio_cues.json",
    "analysis/audio/extracted_manifest.json",
    "analysis/gameplay/extracted/audio/cues.json",
    "analysis/gameplay/extracted/audio/sound_cues.json",
    "analysis/gameplay/extracted/audio/sound_system.json",
    "analysis/parity/p20_full_playthrough.trace.jsonl",
    "analysis/parity/p20_trace_golden.json",
    "analysis/parity/p20_av_cue_table.json",
    "analysis/parity/p20_original_goldens.json",
    "data/audio/audio_catalog.json",
    "data/audio/audio_cue_manifest.json",
    "data/config/audio_cues.json",
]
candidate_meta = {}
for rel in candidate_files:
    path = WT / rel
    if path.exists():
        candidate_meta[rel] = {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
    else:
        candidate_meta[rel] = {"exists": False}

pins = {
    "schema": "par10.evidence-pins/1",
    "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "candidate": {
        "worktree": str(WT),
        "tip": git_wt("rev-parse", "HEAD"),
        "tip_subject": git_wt("log", "-1", "--format=%s"),
        "dirty_tracked_files": len(git_wt("status", "--porcelain").splitlines()),
        "report_branch_base_main": git_repo("rev-parse", "HEAD"),
        "files": candidate_meta,
    },
    "original_cache": {
        "shipping_exe": fmeta(Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")),
        "launcher_exe": fmeta(Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK.exe")),
        "paks": {
            name: fmeta(Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks") / name)
            for name in ["PUKEY_GODDESS_SHOT_TRICK-Windows.utoc", "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas",
                         "PUKEY_GODDESS_SHOT_TRICK-Windows.pak", "global.utoc", "global.ucas"]
        },
        "p13_recovered_av_cues": {
            "git_object": "e96359cb:analysis/gameplay/av_cues_recovered.json",
            "bytes": (P / "av_cues_recovered.json").stat().st_size,
            "sha256": sha256_file(P / "av_cues_recovered.json"),
        },
    },
    "build_tools": {
        "binka_dll": fmeta(ROOT / "work" / "wt_p95" / "tools" / "audio" / "_build" / "binka.dll") if (ROOT / "work" / "wt_p95" / "tools" / "audio" / "_build" / "binka.dll").exists() else None,
        "ooz_dll": fmeta(ROOT / "work" / "ooz_src" / "build" / "ooz.dll") if (ROOT / "work" / "ooz_src" / "build" / "ooz.dll").exists() else None,
    },
    "helper_refs": helpers,
    "evidence_files": evidence_files,
    "limitations": {
        "candidate_pkg_on_disk": False,
        "ffmpeg_ffprobe": "unavailable on this RDP (host_av_cli info: CreateProcess failed win32 error 2)",
        "original_runtime_audio_capture": "not available; the 3 imported original captures (p02, p49.boot_title, p49.late_flow) contain 0 audio and 0 video records",
        "ps4_hardware": "not run from this host audit",
    },
}
with open(EV / "pins.json", "w", encoding="utf-8") as f:
    json.dump(pins, f, indent=1, ensure_ascii=False)
print("evidence files:", len(evidence_files) + 1)
print("pins.json bytes", (EV / "pins.json").stat().st_size, "sha256", sha256_file(EV / "pins.json"))
for e in evidence_files:
    print(" ", e["path"], e["bytes"], e["sha256"][:16])
