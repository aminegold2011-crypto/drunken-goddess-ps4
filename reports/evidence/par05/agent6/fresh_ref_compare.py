#!/usr/bin/env python3
"""P05-B: compare the candidate port against a FRESH original capture (p49 boot_title plan).

For the 13 fresh boot_title frames (C:\\dgps4-a6\\work\\par05\\orig_fresh\\run01\\shots):
  1. fresh-vs-committed pixel diff stats (MAE, PSNR, changed px, coarse grid, diff bbox)
  2. fresh-original vs candidate-port frames using p88_parity's own three-clear matte
     + P18 UI verdict + imgdiff full-frame metrics.
  3. side-by-side with the committed-original parity entry for the same mapping entry.
Writes fresh_ref_compare.json and prints a table. No frames are committed.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(r"C:\dgps4-a6\work\wt_par05")
WORK = Path(r"C:\dgps4-a6\work\par05")
FRESH_RUN = WORK / "orig_fresh" / "run01"
PORT_FRAMES = WORK / "port_frames"
sys.path.insert(0, str(REPO / "tools" / "ui"))
import p88_parity as P88  # noqa: E402

commit_manifest = json.loads((REPO / "analysis/rev/captures/p49/boot_title/manifest.json").read_text())
committed_evidence = json.loads((REPO / "analysis/ui/runtime/p88_parity.json").read_text())
fresh_evidence = json.loads((WORK / "p88_parity_fresh.json").read_text())
mapping = json.loads((REPO / "analysis/ui/runtime/p88_shot_mapping.json").read_text())
entry_by_ref = {e["reference_file"]: e for e in mapping["entries"]}
ev_by_id = {e["id"]: e for e in committed_evidence["entries"]}
fev_by_id = {e["id"]: e for e in fresh_evidence["entries"]}

manifest_by_raw = {s["raw_name"]: s for s in commit_manifest["shots"]}


def load_rgb(path_or_bytes):
    if isinstance(path_or_bytes, (bytes, bytearray)):
        im = Image.open(io.BytesIO(path_or_bytes)).convert("RGB")
    else:
        im = Image.open(path_or_bytes).convert("RGB")
    return np.asarray(im, dtype=np.int16)


def ssim_luma(a_rgb, b_rgb):
    # Global SSIM on luma (8x8 window via uniform filter approximation, global mean)
    a = (0.299 * a_rgb[:, :, 0] + 0.587 * a_rgb[:, :, 1] + 0.114 * a_rgb[:, :, 2])
    b = (0.299 * b_rgb[:, :, 0] + 0.587 * b_rgb[:, :, 1] + 0.114 * b_rgb[:, :, 2])
    mu_a, mu_b = a.mean(), b.mean()
    va, vb = a.var(), b.var()
    cov = ((a - mu_a) * (b - mu_b)).mean()
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    return float(((2 * mu_a * mu_b + c1) * (2 * cov + c2)) /
                 ((mu_a ** 2 + mu_b ** 2 + c1) * (va + vb + c2)))


out = {"schema": "dgps4.par05_fresh_ref_compare/1", "fresh_run": str(FRESH_RUN),
       "port_frames": str(PORT_FRAMES), "entries": []}

# --- Part 1: fresh vs committed original (13 boot_title shots) ---
print("== fresh original vs committed original (boot_title) ==")
print(f"{'tag':30s} {'MAE':>7s} {'PSNR':>6s} {'>8px':>7s} {'diff%':>6s} {'max':>4s} {'SSIM':>6s}  grid(2x4 row MAE) / >8 bbox")
fresh_committed = []
for s in commit_manifest["shots"]:
    raw = s["raw_name"]
    tag = s["tag"]
    cb = base64.b64decode((REPO / "analysis/rev/captures/p49/boot_title" / s["b64_file"]).read_bytes())
    fresh_p = FRESH_RUN / "shots" / raw
    fb = fresh_p.read_bytes()
    a = load_rgb(cb)
    b = load_rgb(fb)
    assert a.shape == b.shape, (tag, a.shape, b.shape)
    d = np.abs(a - b)
    dm = d.max(axis=2)
    mae = float(d.mean())
    mse = float((d.astype(np.float64) ** 2).mean())
    psnr = float(10 * np.log10(255.0 ** 2 / max(1e-9, mse)))
    changed8 = int((dm > 8).sum())
    frac = changed8 / dm.size
    ys, xs = np.where(dm > 8)
    bbox = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1] if len(xs) else None
    # coarse grid 6 cols x 4 rows of per-cell mean abs diff and >8 count
    gh, gw, rows, cols = 540 // 4, 960 // 6, 4, 6
    grid = []
    for r in range(rows):
        row = []
        for c in range(cols):
            cell = d[r * gh:(r + 1) * gh, c * gw:(c + 1) * gw]
            row.append(round(float(cell.mean()), 2))
        grid.append(row)
    ssim = ssim_luma(a.astype(np.float64), b.astype(np.float64))
    rec = {
        "tag": tag, "raw_name": raw, "state": s["state"],
        "committed_png_sha256": hashlib.sha256(cb).hexdigest(),
        "fresh_png_sha256": hashlib.sha256(fb).hexdigest(),
        "committed_png_bytes": len(cb), "fresh_png_bytes": len(fb),
        "mean_abs_diff_rgb": round(mae, 4), "psnr_db": round(psnr, 2),
        "ssim_luma_global": round(ssim, 4),
        "changed_gt8_pixels": changed8, "changed_gt8_fraction": round(frac, 6),
        "max_abs_diff": int(d.max()), "diff_bbox_xyxy_gt8": bbox,
        "grid_4x6_mean_abs_diff": grid,
    }
    fresh_committed.append(rec)
    print(f"{tag:30s} {mae:7.3f} {psnr:6.2f} {changed8:7d} {frac*100:5.2f}% {int(d.max()):4d} {ssim:6.3f}  {[grid[0], grid[1]]} bbox={bbox}")
out["fresh_vs_committed"] = fresh_committed

# --- Part 2: fresh original vs port frames with p88_parity machinery ---
print("\n== fresh original (boot_title) vs candidate port (three-clear matte + imgdiff) ==")
port_cache = {}
imgdiff = REPO / "tools/parity/imgdiff.py"
pairs_dir = WORK / "fresh_ref_pairs"
pairs_dir.mkdir(parents=True, exist_ok=True)
content_entries = []
for s in commit_manifest["shots"]:
    raw = s["raw_name"]
    tag = s["tag"]
    entry = entry_by_ref.get(raw)
    rec = {"tag": tag, "raw_name": raw, "reference_file": raw}
    if entry is None:
        rec["status"] = "no_mapping_entry"
        out["entries"].append(rec)
        print(f"{tag:30s} NO MAPPING")
        continue
    rec["id"] = entry["id"]
    rec["mapping"] = entry["mapping"]
    rec["port_scenario"] = entry.get("port_scenario")
    scenario = entry.get("port_scenario")
    if scenario is None:
        rec["status"] = "no_port_scenario"
        out["entries"].append(rec)
        print(f"{tag:30s} no_port_scenario")
        continue
    if scenario not in port_cache:
        info, runtime, errs = P88.load_port_scenario(PORT_FRAMES, scenario)
        port_cache[scenario] = (info, runtime, errs)
    info, runtime, errs = port_cache[scenario]
    fresh_p = FRESH_RUN / "shots" / raw
    fresh = P88.hash_png_and_decode(fresh_p)
    res = P88.analyze_scenario_pair(runtime, fresh["rgb"], fresh["width"], fresh["height"])
    full = P88.run_full_frame(imgdiff, WORK / "fresh_ref_imgdiff", entry["id"], fresh_p,
                              PORT_FRAMES / (scenario + ".png"))
    rec.update({
        "status": "compared",
        "fresh_reference_sha256": fresh["png_sha256"],
        "port_png_sha256": info["png_sha256"],
        "port_exe_fnv_matches_sidecar": info.get("sidecar_fnv1a64_matches_rgba_opaque"),
        "ui_only": res["ui_only"],
        "opaque": res["ui_layer"]["opaque"],
        "opaque_bbox_xyxy": res.get("opaque_bbox_xyxy"),
        "matte": res["matte"],
        "regions_opaque": res.get("regions_opaque"),
        "full_frame": full,
    })
    # committed-ref parity entry for the same id (three-clear matte, opaque)
    ce = ev_by_id.get(entry["id"], {})
    cf = fev_by_id.get(entry["id"], {})
    rec["committed_ref_parity"] = {
        "ui_verdict": (ce.get("ui_only") or {}).get("verdict"),
        "opaque_mae": ((ce.get("ui_layer") or {}).get("opaque") or {}).get("mae_rgb"),
        "full_frame_verdict": (ce.get("full_frame") or {}).get("verdict"),
        "full_frame_mae": ((ce.get("full_frame") or {}).get("metrics") or {}).get("mae_rgb"),
        "fresh_render_ui_verdict": (cf.get("ui_only") or {}).get("verdict"),
        "fresh_render_opaque_mae": ((cf.get("ui_layer") or {}).get("opaque") or {}).get("mae_rgb"),
    }
    out["entries"].append(rec)
    op = res["ui_layer"]["opaque"]
    ui = res["ui_only"]
    fm = full["metrics"]
    print(f"{tag:30s} -> {scenario:22s} UI={ui['verdict']:12s} opaqueMAE={op['mae_rgb']:6.2f} "
          f"full={full['verdict']:4s} fullMAE={fm['mae_rgb']:6.2f} SSIM={fm['ssim_luma']:.3f} "
          f"| committed-ref UI={rec['committed_ref_parity']['ui_verdict']} opaqueMAE={rec['committed_ref_parity']['opaque_mae']}")
    if entry["id"] not in content_entries:
        content_entries.append(entry["id"])

(WORK / "fresh_ref_compare.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print("\nwrote", WORK / "fresh_ref_compare.json")
