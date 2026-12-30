#!/usr/bin/env python3
"""Package p23 GNM 3D renderer evidence + compute parity metrics vs p02 captures.

Inputs live in a local work directory (raw .png captures are never committed):

    <work>/<name>.png             dg_scene3d_cli capture (960x540 or 1920x1080)
    <work>/<name>.json            dg_scene3d_cli capture stats JSON
    <work>/<name>.gnm_plan.json   GNM 3D render plan dump (--gnm-plan)
    <ref-dir>/*.png               original p02 gameplay screenshots (960x540)

Outputs under --out-dir (committed, compact):

    captures/<name>.ppm           P6 RGB copy of the selected captures
    stats/<name>.json             capture stats
    stats/<name>.gnm_plan.json    GNM plan stats / resource tables
    shader_manifest_base.json     PSBC .sb validation manifest (copy)
    parity_vs_p02.json            quantitative comparison against p02 refs
    sha256sums.txt                sha256 of every file copied/generated

Requires Pillow (PIL). Deterministic: no timestamps are written.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageStat
except ImportError:  # pragma: no cover
    print("error: Pillow is required (python -m pip install pillow)", file=sys.stderr)
    raise

SCHEMA = "dgps4.p23_parity.v1"
DEFAULT_CAPTURES = [
    "bar_scene",
    "bar_fam_standby_f0",
    "bar_fam_standby_f3",
    "bar_trick_overlay",
    "bar_ghost_overlay",
    "bar_scene_1080p",
]
DEFAULT_PPM = ["bar_scene", "bar_fam_standby_f0", "bar_trick_overlay"]
REF_SIZE = (960, 540)
PARITY_EXCLUDE = {"bar_scene_1080p"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def luma_hist16(luma: Image.Image) -> list[int]:
    hist = luma.histogram()
    bins = [0] * 16
    for i in range(256):
        bins[i // 16] += hist[i]
    return bins


def hist_intersection(a: list[int], b: list[int]) -> float:
    total_a = sum(a)
    total_b = sum(b)
    if total_a == 0 or total_b == 0:
        return 0.0
    return sum(min(x, y) for x, y in zip(a, b)) / float(total_a)


def compare_pair(cap: Image.Image, ref: Image.Image) -> dict:
    a = cap.convert("RGB")
    b = ref.convert("RGB")
    n = a.width * a.height
    diff = ImageChops.difference(a, b)
    stat = ImageStat.Stat(diff)
    mean_abs = sum(stat.mean) / 3.0
    # RMS over all channels: sqrt(mean(d^2)) using per-channel stddev^2 + mean^2.
    sq = 0.0
    for ch in range(3):
        sq += (stat.stddev[ch] ** 2) + (stat.mean[ch] ** 2)
    mse = sq / 3.0
    rmse = mse ** 0.5
    psnr = 99.0 if mse <= 1e-9 else 10.0 * math.log10(255.0 * 255.0 / mse)
    # Fraction of pixels with any channel differing by more than 32/255.
    mask = None
    for ch in diff.split():
        m = ch.point(lambda v: 255 if v > 32 else 0)
        mask = m if mask is None else ImageChops.lighter(mask, m)
    hist = mask.histogram()
    frac_gt32 = hist[255] / float(n)
    la = a.convert("L")
    lb = b.convert("L")
    sa = ImageStat.Stat(la)
    sb = ImageStat.Stat(lb)
    ha = luma_hist16(la)
    hb = luma_hist16(lb)
    # Mean per-channel values for composition diagnostics.
    ca = ImageStat.Stat(a).mean
    cb = ImageStat.Stat(b).mean
    return {
        "mean_abs_diff_0_255": round(mean_abs, 4),
        "rmse": round(rmse, 4),
        "psnr_db": round(min(psnr, 99.0), 4),
        "frac_pixels_any_channel_diff_gt32": round(frac_gt32, 6),
        "luma_mean_capture": round(sa.mean[0], 4),
        "luma_mean_ref": round(sb.mean[0], 4),
        "luma_std_capture": round(sa.stddev[0], 4),
        "luma_std_ref": round(sb.stddev[0], 4),
        "luma_hist16_intersection": round(hist_intersection(ha, hb), 6),
        "rgb_mean_capture": [round(v, 3) for v in ca],
        "rgb_mean_ref": [round(v, 3) for v in cb],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work-dir", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--ref-dir", type=Path, default=None)
    ap.add_argument("--captures", nargs="*", default=DEFAULT_CAPTURES)
    ap.add_argument("--ppm", nargs="*", default=DEFAULT_PPM)
    ap.add_argument("--shader-manifest", type=Path, default=None)
    args = ap.parse_args()

    out = args.out_dir
    (out / "captures").mkdir(parents=True, exist_ok=True)
    (out / "stats").mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    captures_meta: dict[str, dict] = {}
    capture_images: dict[str, Image.Image] = {}

    for name in args.captures:
        png = args.work_dir / f"{name}.png"
        if not png.exists():
            print(f"skip missing capture {png}", file=sys.stderr)
            continue
        img = Image.open(png)
        img.load()
        rgb = img.convert("RGB")
        capture_images[name] = rgb
        meta = {"width": rgb.width, "height": rgb.height,
                "png_sha256": sha256_file(png)}
        if name in args.ppm:
            ppm_path = out / "captures" / f"{name}.ppm"
            rgb.save(ppm_path, format="PPM")
            meta["ppm"] = f"captures/{name}.ppm"
            meta["ppm_bytes"] = ppm_path.stat().st_size
            written.append(ppm_path)
        for suffix, out_suffix in ((f"{name}.json", f"{name}.json"),
                                   (f"{name}.gnm_plan.json", f"{name}.gnm_plan.json")):
            src = args.work_dir / suffix
            if src.exists():
                dst = out / "stats" / out_suffix
                shutil.copyfile(src, dst)
                written.append(dst)
                if suffix.endswith("gnm_plan.json"):
                    plan = json.loads(src.read_text(encoding="utf-8"))
                    meta["gnm_plan"] = {
                        "draws": plan["stats"]["draws"],
                        "overlay_draws": plan["stats"]["overlay_draws"],
                        "unique_meshes": plan["stats"]["unique_meshes"],
                        "unique_textures": plan["stats"]["unique_textures"],
                        "logical_gpu_bytes": plan["stats"]["logical_gpu_bytes"],
                    }
                else:
                    stats = json.loads(src.read_text(encoding="utf-8"))
                    meta["render"] = {
                        "draw_calls": stats["render"]["draw_calls"],
                        "triangles_submitted": stats["render"]["triangles_submitted"],
                        "overlay_draws": stats["render"]["overlay_draws"],
                        "render_ms": stats["render"]["render_ms"],
                    }
        captures_meta[name] = meta

    if args.shader_manifest is not None and args.shader_manifest.exists():
        dst = out / "shader_manifest_base.json"
        # Repository policy requires LF text files on every platform; the PSBC
        # manifest is generated on Windows but must be committed with LF.
        manifest_text = (args.shader_manifest.read_text(encoding="utf-8")
                         .replace("\r\n", "\n").replace("\r", "\n"))
        dst.write_text(manifest_text, encoding="utf-8", newline="\n")
        written.append(dst)

    parity = {
        "schema": SCHEMA,
        "generator": "tools/rendering/p23_evidence.py",
        "captures": captures_meta,
        "references": [],
        "pairs": [],
        "note": (
            "References are original p02 D3D11 gameplay screenshots (960x540) captured from "
            "the shipping build; they include 2D gameplay UI, visual-novel flipbook overlays, "
            "lighting and post-processing. Captures here are raw unlit base-colour CPU "
            "reference renders of the recovered 3D scene + flipbook atlas pages from the "
            "recovered bar-round camera (BP_WarpPoint_C_1.Camera). Pixel differences are "
            "therefore expected; the metrics quantify the gap and track convergence."
        ),
    }

    if args.ref_dir and args.ref_dir.exists():
        refs = sorted(p for p in args.ref_dir.glob("*.png"))
        loaded_refs = []
        for rp in refs:
            rimg = Image.open(rp)
            rimg.load()
            if rimg.size != REF_SIZE:
                continue
            rmeta = {"file": rp.name, "width": rimg.width, "height": rimg.height,
                     "sha256": sha256_file(rp)}
            parity["references"].append(rmeta)
            loaded_refs.append((rp.name, rimg.convert("RGB")))
        for cap_name, cap_img in capture_images.items():
            if cap_name in PARITY_EXCLUDE or (cap_img.width, cap_img.height) != REF_SIZE:
                continue
            for ref_name, ref_img in loaded_refs:
                m = compare_pair(cap_img, ref_img)
                m["capture"] = cap_name
                m["reference"] = ref_name
                parity["pairs"].append(m)
        # Mark the primary pair: Fam standby overlay frame 0 vs the p02 bar idle shot.
        for p in parity["pairs"]:
            if p["capture"] == "bar_fam_standby_f0" and p["reference"].startswith("057_"):
                parity["primary_pair"] = {
                    "capture": p["capture"], "reference": p["reference"],
                    "mean_abs_diff_0_255": p["mean_abs_diff_0_255"],
                    "psnr_db": p["psnr_db"],
                    "luma_hist16_intersection": p["luma_hist16_intersection"],
                }

    parity_path = out / "parity_vs_p02.json"
    parity_path.write_text(json.dumps(parity, indent=2, sort_keys=False) + "\n",
                           encoding="utf-8", newline="\n")
    written.append(parity_path)

    # sha256sums.txt covers every file in the output directory except itself.
    lines = []
    for path in sorted(out.rglob("*")):
        if not path.is_file():
            continue
        if path.name == "sha256sums.txt":
            continue
        lines.append(f"{sha256_file(path)}  {path.relative_to(out).as_posix()}")
    sums_path = out / "sha256sums.txt"
    sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    total = sum(p.stat().st_size for p in written if p.exists())
    print(f"p23 evidence: {len(captures_meta)} captures, {len(parity['pairs'])} parity pairs, "
          f"{len(lines)} files hashed, {total} bytes copied/generated")
    if "primary_pair" in parity:
        pp = parity["primary_pair"]
        print(f"primary pair {pp['capture']} vs {pp['reference']}: "
              f"mean_abs_diff={pp['mean_abs_diff_0_255']} psnr={pp['psnr_db']} dB "
              f"luma_hist16={pp['luma_hist16_intersection']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
