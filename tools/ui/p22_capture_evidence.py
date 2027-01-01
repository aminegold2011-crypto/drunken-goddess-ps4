#!/usr/bin/env python3
"""Capture and evidence collector for task p22 (wave-5 real 2D UI renderer).

Runs the host real-asset UI demo (``dg_ui_real_demo``) over the extracted
widget-tree layouts, the converted dgpack bundle and the prebaked font atlas
for the title/settings/bar/search/result frames, compares the captures against
the p02 original screenshots with the p52 parity comparator, cross-checks the
``quad`` (software slip sink) and ``d04`` (Renderer software backend through
D04RenderSink) paths on the same frame, and writes a compact committed evidence
JSON (no images or raw game data).

Default invocation from the repo root (Windows workspace layout):

    python tools/ui/p22_capture_evidence.py --run \
        --demo build/host/bin/dg_ui_real_demo.exe \
        --bundle C:/dgps4-cache/bundle \
        --pages-dir C:/dgps4-cache/analysis/fonts/atlas \
        --out-dir C:/dgps4-a24/captures_final \
        --p52tools C:/dgps4-a24/p52tools \
        --p02-shots C:/dgps4-a24/orig/p02/analysis/rev/captures/shots

The PNG captures and imgdiff reports live in a workspace directory outside the
repo (images are never committed); only ``--evidence`` is written inside the
repo.  Pass ``--collect-only`` to rebuild the evidence JSON from captures that
already exist in ``--out-dir`` without invoking the binaries.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.p22_capture_evidence/1"

# Required frames plus the supporting widget layouts used by the parity pairs.
FRAMES = [
    ("title", "quad", "title_quad_960", 960, 540),
    ("title", "d04", "title_d04_960", 960, 540),
    ("title", "d04", "title_d04_1920", 1920, 1080),
    ("settings", "quad", "settings_quad_960", 960, 540),
    ("settings", "d04", "settings_d04_960", 960, 540),
    ("bar_drink", "quad", "bar_drink_quad_960", 960, 540),
    ("bar_drink", "d04", "bar_drink_d04_960", 960, 540),
    ("search_mode", "quad", "search_mode_quad_960", 960, 540),
    ("search_mode", "d04", "search_mode_d04_960", 960, 540),
    ("result", "quad", "result_quad_960", 960, 540),
    ("result", "d04", "result_d04_960", 960, 540),
    ("WB_Title", "quad", "WB_Title_960", 960, 540),
    ("WB_Setting", "quad", "WB_Setting_960", 960, 540),
    ("WB_GameMenu", "quad", "WB_GameMenu_960", 960, 540),
    ("WB_GameOver", "quad", "WB_GameOver_960", 960, 540),
    ("WB_GameOver_Gauge", "quad", "WB_GameOver_Gauge_960", 960, 540),
    ("WB_SoulResult", "quad", "WB_SoulResult_960", 960, 540),
    ("WB_SoulTrickResult", "quad", "WB_SoulTrickResult_960", 960, 540),
    ("WB_LanguageSelect", "quad", "WB_LanguageSelect_960", 960, 540),
    ("WB_MainGame", "quad", "WB_MainGame_960", 960, 540),
    ("WB_MainGame_Board", "quad", "WB_MainGame_Board_960", 960, 540),
    ("WB_MainGame_StatusCheck", "quad", "WB_MainGame_StatusCheck_960", 960, 540),
    ("WB_MainGame_BeforeStart_V2", "quad", "WB_MainGame_BeforeStart_V2_960", 960, 540),
    ("WB_SearchLevelRoundBanner", "quad", "WB_SearchLevelRoundBanner_960", 960, 540),
    ("WB_SearchMode", "quad", "WB_SearchMode_960", 960, 540),
    ("WB_MainGame_DrinkResult", "quad", "WB_MainGame_DrinkResult_960", 960, 540),
    ("WB_RewardAcceptDialogue", "quad", "WB_RewardAcceptDialogue_960", 960, 540),
    ("WB_ItemGet", "quad", "WB_ItemGet_960", 960, 540),
    ("WB_TipsList", "quad", "WB_TipsList_960", 960, 540),
]

# name, p02 reference screenshot, our candidate capture.  Kept in sync with
# the p52 parity comparison list (default tolerance profile, 960x540 canvas).
PARITY_PAIRS = [
    ("title", "139_title_after_save_b.png", "title_quad_960.png"),
    ("settings", "010_settings_from_title.png", "settings_quad_960.png"),
    ("settings_language", "012_settings_language.png", "WB_LanguageSelect_960.png"),
    ("pause_menu", "127_ingame_pause4.png", "WB_GameMenu_960.png"),
    ("result_gauge", "121_after_level_ok2.png", "WB_GameOver_960.png"),
    ("result_level", "121_after_level_ok2.png", "WB_SoulResult_960.png"),
    ("bar_idle", "057_bar_idle_1.png", "WB_MainGame_960.png"),
    ("search_bar", "162_search_bar_choose5.png", "WB_MainGame_Board_960.png"),
    ("search_talk", "152_search_talk_d1.png", "WB_SearchLevelRoundBanner_960.png"),
    ("drink_choose", "086_drink_choose_mid.png", "bar_drink_quad_960.png"),
]

QUAD_VS_D04 = [
    ("title", "title_quad_960.png", "title_d04_960.png"),
    ("settings", "settings_quad_960.png", "settings_d04_960.png"),
    ("bar_drink", "bar_drink_quad_960.png", "bar_drink_d04_960.png"),
]

METRIC_KEYS = (
    "ssim_luma", "mae_rgb", "psnr_db", "changed_pixel_fraction", "max_abs_diff",
    "failing_tiles", "hard_fail_tiles", "failing_tile_fraction", "edge_ratio",
    "tile_reason_counts",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise SystemExit(
            "command failed (%d): %s\n%s\n%s" % (
                result.returncode, " ".join(cmd), result.stdout[-2000:], result.stderr[-2000:])
        )
    return result


def run_frames(args, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for screen, backend, name, width, height in FRAMES:
        cmd = [
            str(args.demo), "--screen", screen,
            "--repo", str(args.repo),
            "--pack-dir", str(args.bundle),
            "--pages-dir", str(args.pages_dir),
            "--width", str(width), "--height", str(height),
            "--backend", backend,
            "--out", str(out_dir / (name + ".png")),
            "--json", str(out_dir / (name + ".json")),
        ]
        print("[capture]", name, screen, backend, "%dx%d" % (width, height), flush=True)
        run(cmd, cwd=args.repo)


def summarize_report(report_path: Path) -> dict:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    metrics = report.get("metrics", {})
    summary_metrics = {key: metrics[key] for key in METRIC_KEYS if key in metrics}
    return {
        "verdict": report.get("verdict"),
        "profile": report.get("profile"),
        "failure_reasons": report.get("failure_reasons", []),
        "metrics": summary_metrics,
        "reference_sha256": report.get("inputs", {}).get("reference", {}).get("sha256"),
        "candidate_sha256": report.get("inputs", {}).get("candidate", {}).get("sha256"),
    }


def run_compare(args, ref: Path, cand: Path, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "report.json"
    cmd = [
        sys.executable, str(args.p52tools / "tools" / "parity" / "imgdiff.py"),
        "compare", str(ref), str(cand), "--out", str(out_dir),
    ]
    # imgdiff exits 1 for a completed FAIL verdict; only a missing report is
    # a tool failure for evidence collection.
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                            errors="replace")
    if not report_path.is_file():
        raise SystemExit(
            "imgdiff did not write report (%d): %s\n%s\n%s" % (
                result.returncode, " ".join(cmd), result.stdout[-2000:], result.stderr[-2000:])
        )
    first_line = next((line.strip() for line in result.stdout.splitlines()
                       if line.strip().startswith("pair:")), "")
    summary = summarize_report(report_path)
    summary["pair_line"] = first_line
    return summary


def collect_frames(out_dir: Path) -> list[dict]:
    captures = []
    for screen, backend, name, width, height in FRAMES:
        json_path = out_dir / (name + ".json")
        png_path = out_dir / (name + ".png")
        if not json_path.is_file() or not png_path.is_file():
            raise SystemExit(f"missing capture {name} in {out_dir} (run with --run first)")
        data = json.loads(json_path.read_text(encoding="utf-8"))
        captures.append({
            "name": name,
            "screen": data.get("screen", screen),
            "asset": data.get("asset"),
            "backend": data.get("backend", backend),
            "viewport": data.get("viewport", [width, height]),
            "nodes": data.get("nodes"),
            "drawn": data.get("drawn"),
            "focus": data.get("focus"),
            "focus_path": data.get("focus_path"),
            "stats": data.get("stats", {}),
            "texture_paths_used": data.get("texture_paths_used", []),
            "font_stacks_used": data.get("font_stacks_used", []),
            "unresolved_resources": data.get("unresolved_resources", []),
            "video_brush_resources": data.get("video_brush_resources", []),
            "material_brush_resources": data.get("material_brush_resources", []),
            "sprite_brush_resources": data.get("sprite_brush_resources", []),
            "library": data.get("library", {}),
            "fonts": data.get("fonts", {}),
            "draw_calls": data.get("draw_calls"),
            "live_textures": data.get("live_textures"),
            "fnv1a64": data.get("fnv1a64"),
            "png_bytes": png_path.stat().st_size,
            "png_sha256": sha256_file(png_path),
            "json_sha256": sha256_file(json_path),
        })
    return captures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--demo", type=Path, default=Path("build/host/bin/dg_ui_real_demo.exe"))
    parser.add_argument("--bundle", type=Path, default=Path("C:/dgps4-cache/bundle"))
    parser.add_argument("--pages-dir", type=Path,
                        default=Path("C:/dgps4-cache/analysis/fonts/atlas"))
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--p52tools", type=Path, default=None)
    parser.add_argument("--p02-shots", type=Path, default=None)
    parser.add_argument("--evidence", type=Path,
                        default=Path("analysis/ui/runtime/p22_capture_evidence.json"))
    parser.add_argument("--run", action="store_true",
                        help="run the demo and parity comparisons before collecting")
    parser.add_argument("--collect-only", action="store_true",
                        help="only collect existing captures/reports into evidence JSON")
    args = parser.parse_args()

    args.repo = args.repo.resolve()
    if not args.demo.is_absolute():
        args.demo = (args.repo / args.demo).resolve()
    args.out_dir = args.out_dir.resolve()
    if not args.evidence.is_absolute():
        args.evidence = args.repo / args.evidence
    args.evidence = args.evidence.resolve()

    if args.collect_only and args.run:
        parser.error("--collect-only and --run are mutually exclusive")

    if args.run:
        if not args.demo.is_file():
            raise SystemExit(f"demo executable not found: {args.demo}")
        run_frames(args, args.out_dir)
        if args.p52tools is None or args.p02_shots is None:
            parser.error("--run needs --p52tools and --p02-shots")
        args.p52tools = args.p52tools.resolve()
        args.p02_shots = args.p02_shots.resolve()
        for name, ref_name, cand_name in PARITY_PAIRS:
            print("[parity]", name, ref_name, "vs", cand_name, flush=True)
            run_compare(args, args.p02_shots / ref_name, args.out_dir / cand_name,
                        args.out_dir / ("diff_" + name))
        for name, quad_name, d04_name in QUAD_VS_D04:
            print("[quad-d04]", name, flush=True)
            run_compare(args, args.out_dir / quad_name, args.out_dir / d04_name,
                        args.out_dir / ("qd_diff_" + name))

    captures = collect_frames(args.out_dir)

    parity = []
    for name, ref_name, cand_name in PARITY_PAIRS:
        report_path = args.out_dir / ("diff_" + name) / "report.json"
        if not report_path.is_file():
            raise SystemExit(f"missing diff report: {report_path}")
        item = summarize_report(report_path)
        item.update({"name": name, "reference": ref_name, "candidate": cand_name})
        parity.append(item)

    quad_vs_d04 = []
    for name, quad_name, d04_name in QUAD_VS_D04:
        report_path = args.out_dir / ("qd_diff_" + name) / "report.json"
        if not report_path.is_file():
            raise SystemExit(f"missing quad/d04 diff report: {report_path}")
        item = summarize_report(report_path)
        item.update({"name": name, "quad": quad_name, "d04": d04_name})
        quad_vs_d04.append(item)

    evidence = {
        "schema": SCHEMA,
        "generator": "tools/ui/p22_capture_evidence.py",
        "inputs": {
            "demo": args.demo.name,
            "bundle": str(args.bundle),
            "pages_dir": str(args.pages_dir),
            "parity_comparator": "p52tools/tools/parity/imgdiff.py",
            "parity_profile": "default",
        },
        "summary": {
            "captures": len(captures),
            "p02_parity_pairs": len(parity),
            "p02_parity_pass": sum(1 for p in parity if p["verdict"] == "PASS"),
            "p02_parity_fail": sum(1 for p in parity if p["verdict"] != "PASS"),
            "quad_vs_d04_pairs": len(quad_vs_d04),
            "quad_vs_d04_pass": sum(1 for p in quad_vs_d04 if p["verdict"] == "PASS"),
        },
        "captures": captures,
        "p02_parity": parity,
        "quad_vs_d04": quad_vs_d04,
    }
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")
    print("wrote", args.evidence, args.evidence.stat().st_size, "bytes")
    print("summary:", json.dumps(evidence["summary"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
