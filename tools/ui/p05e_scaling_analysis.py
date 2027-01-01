#!/usr/bin/env python3
"""P05-E resolution / scaling parity analysis (agent-25 helper, par05).

Inputs (all reproducible from the repo + a candidate render root):
  * committed original 960x540 captures:
      analysis/rev/captures/p49/boot_title/shots/*.png.b64
  * fresh original 1280x720 captures made by agent-25 on the shipping exe
    (sha256 9c657b78...): analysis/rev/captures/p49/boot_title_1280/shots/*.png.b64
  * candidate host renders of origin/agent-2/p95 @ 2c594d42
    (`dg_ui_real_flow_demo.exe --viewport WxH --scenario S --png ...`, 19
    scenarios x 4 16:9 viewports + 5 scenarios x 3 extra-aspect viewports),
    generated into a directory that has `render_summary.json`.

Outputs a deterministic JSON + text table.  Run `--check` against the
committed JSON to prove reproducibility.

Requires: python 3.10+, pillow, numpy, scikit-image.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity

REPO = Path(__file__).resolve().parents[2]
DEFAULT_ORIG960 = REPO / "analysis/rev/captures/p49/boot_title"
DEFAULT_ORIG1280 = REPO / "analysis/rev/captures/p49/boot_title_1280"
FRAME_W, FRAME_H = 960, 540
ORIG_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
UNIFORM_AREA_1280_960 = (1280 * 720) / (960 * 540)

# fresh 1280x720 shot -> committed 960x540 original (nearest by 13x14 MAE
# matrix), candidate scenario, curation note.  p14 is a capture-label mismatch
# (content is the Language Settings tab, not Difficulty) and is kept truthful.
PAIRS = [
    ("p1", "001_p1.png", "001_01_lang_select.png", "language_select",
     "Language Select, English focused, Confirm disabled, mascot bottom-right"),
    ("p2", "002_p2.png", "001_01_lang_select.png", "language_select",
     "Language Select repeat frame (default state)"),
    ("p3_hover", "003_p3_hover.png", "002_02_lang_select_confirm_hover.png", "language_select",
     "Language Select with Confirm hover highlight"),
    ("p4_legal", "004_p4_legal.png", "003_03_legal_notice.png", "boot",
     "Legal notice (alcohol warning)"),
    ("p5_splash", "005_p5_splash.png", None, None,
     "Legal notice fading to black (mean luma 0.24, Skip button faintly visible); no 960 counterpart"),
    ("p6", "006_p6.png", "004_04_splash_alliance.png", None,
     "White splash frame; matches 960 splash_alliance; no port scenario"),
    ("p7", "007_p7.png", "005_04b_boot_video_card.png", None,
     "Boot video card frame; matches 960 boot_video_card; no port scenario"),
    ("p8", "008_p8.png", None, None,
     "Second boot video frame (pink/black art, Skip button); no 960 counterpart"),
    ("p9_title", "009_p9_title.png", "006_05_title.png", "title_default",
     "Title screen (Ver.1.0.2)"),
    ("p10_title_b", "010_p10_title_b.png", "006_05_title.png", "title_default",
     "Second title frame; nearest 960 original is 006_05_title (MAE 6.95 vs 8.5 for 010_09_title_after_settings)"),
    ("p11_settings_general", "011_p11_settings_general.png", "007_06_settings_general.png",
     "settings_basic", "Settings / General Settings tab"),
    ("p12_settings_sound", "012_p12_settings_sound.png", "008_07_settings_sound.png",
     "settings_sound", "Settings / Sound Settings tab"),
    ("p13_settings_language", "013_p13_settings_language.png", "009_08_settings_language.png",
     "settings_language", "Settings / Language Settings tab"),
    ("p14_difficulty", "014_p14_difficulty.png", "009_08_settings_language.png",
     "settings_language",
     "CAPTURE LABEL MISMATCH: tag says p14_difficulty but frame is Language Settings; "
     "clicks (1080,600) then (640,431) never opened Difficulty; closest 960 is 009_08_settings_language "
     "(MAE 5.59) not 011_10_difficulty (MAE 29.5); no fresh 1280x720 Difficulty original exists"),
]
CLAIMED_960_FOR_P14 = "011_10_difficulty.png"

HEADING_ORIG = {
    "settings_general": "007_06_settings_general.png",
    "settings_sound": "008_07_settings_sound.png",
    "settings_language": "009_08_settings_language.png",
    "difficulty": "011_10_difficulty.png",
}
HEADING_FRESH = {
    "settings_general": "011_p11_settings_general.png",
    "settings_sound": "012_p12_settings_sound.png",
    "settings_language": "013_p13_settings_language.png",
}
HEADING_CAND = {
    "settings_general": "settings_basic",
    "settings_sound": "settings_sound",
    "settings_language": "settings_language",
    "difficulty": "difficulty_select",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)


def png_rgb(raw: bytes) -> np.ndarray:
    im = Image.open(io.BytesIO(raw))
    im.load()
    return np.asarray(im.convert("RGB"), dtype=np.uint8)


def downscale(rgb: np.ndarray, w: int = FRAME_W, h: int = FRAME_H) -> np.ndarray:
    im = Image.fromarray(rgb, "RGB")
    if im.size == (w, h):
        return rgb
    return np.asarray(im.resize((w, h), Image.LANCZOS), dtype=np.uint8)


def mae(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean())


def pct_diff(a: np.ndarray, b: np.ndarray, thr: int) -> float:
    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2)
    return float((d > thr).mean() * 100.0)


def ssim_gray(a: np.ndarray, b: np.ndarray) -> float:
    ga = np.asarray(Image.fromarray(a, "RGB").convert("L"), dtype=np.float64)
    gb = np.asarray(Image.fromarray(b, "RGB").convert("L"), dtype=np.float64)
    return float(structural_similarity(ga, gb, data_range=255.0))


def compare(a: np.ndarray, b: np.ndarray) -> dict:
    return {
        "mae": round(mae(a, b), 4),
        "ssim_gray": round(ssim_gray(a, b), 5),
        "pct_gt8": round(pct_diff(a, b, 8), 3),
        "pct_gt32": round(pct_diff(a, b, 32), 3),
    }


def masks(rgb: np.ndarray) -> dict:
    r = rgb[..., 0].astype(np.int16)
    g = rgb[..., 1].astype(np.int16)
    b = rgb[..., 2].astype(np.int16)
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    return {
        "pink": (r >= 170) & (g <= 90) & (b >= 40) & (b <= 180) & ((r - g) >= 110),
        "green": (g >= 130) & ((g - r) >= 60) & ((g - b) >= 30),
        "bright_neutral": (mn >= 140) & ((mx - mn) <= 45),
    }


def mask_stats(rgb: np.ndarray, m: np.ndarray) -> dict:
    h, w = m.shape
    n = int(m.sum())
    if n == 0:
        return {"count": 0, "frac": 0.0, "bbox_norm": None, "centroid_norm": None}
    ys, xs = np.nonzero(m)
    return {
        "count": n,
        "frac": round(n / float(w * h), 6),
        "bbox_norm": [round(float(xs.min()) / w, 5), round(float(ys.min()) / h, 5),
                      round(float(xs.max() + 1) / w, 5), round(float(ys.max() + 1) / h, 5)],
        "centroid_norm": [round(float(xs.mean()) / w, 5), round(float(ys.mean()) / h, 5)],
    }


def frame_masks(rgb: np.ndarray) -> dict:
    return {k: mask_stats(rgb, m) for k, m in masks(rgb).items()}


def bbox_delta(a, b):
    if not a or not b:
        return None
    return [round(abs(x - y), 5) for x, y in zip(a, b)]


def max_delta(a, b):
    d = bbox_delta(a, b)
    return None if d is None else max(d)


def area_ratio(m_hi: dict, m_lo: dict):
    out = {}
    for k in ("pink", "green", "bright_neutral"):
        out[k] = round(m_hi[k]["count"] / m_lo[k]["count"], 4) if m_lo[k]["count"] else None
    return out


def color_bbox_max_delta(m_a: dict, m_b: dict):
    vals = [max_delta(m_a[k]["bbox_norm"], m_b[k]["bbox_norm"]) for k in ("pink", "green")]
    vals = [v for v in vals if v is not None]
    return max(vals) if vals else None


def bbox_deltas(m_a: dict, m_b: dict) -> dict:
    return {
        "by_mask": {k: bbox_delta(m_a[k]["bbox_norm"], m_b[k]["bbox_norm"])
                    for k in ("pink", "green", "bright_neutral")},
        "max": max((v for v in (max_delta(m_a[k]["bbox_norm"], m_b[k]["bbox_norm"])
                                for k in ("pink", "green", "bright_neutral"))
                    if v is not None), default=None),
    }


def heading_probe(rgb: np.ndarray, top_frac: float = 0.14) -> dict:
    """Green heading ('SETTINGS'/'Difficulty') bounding box in the top band."""
    m = masks(rgb)["green"].copy()
    h, w = m.shape
    m[int(h * top_frac):, :] = False
    n = int(m.sum())
    if n == 0:
        return {"count": 0, "bbox_norm": None, "size_px": None}
    ys, xs = np.nonzero(m)
    return {
        "count": n,
        "bbox_px": [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)],
        "bbox_norm": [round(float(xs.min()) / w, 5), round(float(ys.min()) / h, 5),
                      round(float(xs.max() + 1) / w, 5), round(float(ys.max() + 1) / h, 5)],
        "size_px": [int(xs.max() + 1 - xs.min()), int(ys.max() + 1 - ys.min())],
    }


def fnv1a64_rgba_opaque(rgb: np.ndarray) -> int:
    a = rgb
    h, w = a.shape[:2]
    n = w * h
    rgba = bytearray(n * 4)
    flat = a.reshape(-1, 3)
    rgba[0::4] = flat[:, 0].tobytes()
    rgba[1::4] = flat[:, 1].tobytes()
    rgba[2::4] = flat[:, 2].tobytes()
    rgba[3::4] = b"\xff" * n
    hv = 0xCBF29CE484222325
    for byte in rgba:
        hv ^= byte
        hv = (hv * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return hv


def decode_bundle(bundle: Path, trace_expected_screenshots: int | None = None) -> tuple[dict, dict]:
    """Decode shots/*.png.b64 from a p49 evidence bundle and verify hashes."""
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    shots = {}
    rows = []
    for s in manifest["shots"]:
        b64p = bundle / s["b64_file"]
        raw = base64.b64decode(b64p.read_bytes())
        sha = sha256_bytes(raw)
        b64_sha = sha256_file(b64p)
        sidecar = (bundle / s["sha256_file"]).read_text(encoding="utf-8").strip().split()[0]
        rgb = png_rgb(raw)
        dims_ok = [rgb.shape[1], rgb.shape[0]] == [s["width"], s["height"]]
        shots[s["raw_name"]] = {
            "tag": s["tag"], "raw_name": s["raw_name"], "sha256": sha,
            "bytes": len(raw), "rgb": rgb,
            "state": s.get("state"), "note": s.get("note"),
        }
        rows.append({
            "tag": s["tag"], "raw_name": s["raw_name"], "png_sha256": sha,
            "bytes": len(raw), "width": int(rgb.shape[1]), "height": int(rgb.shape[0]),
            "sha_matches_manifest": sha == s["png_sha256"],
            "sha_matches_sidecar": sha == sidecar,
            "b64_sha256_matches_manifest": b64_sha == s["b64_sha256"],
            "dims_match_manifest": dims_ok,
        })
    trace_path = bundle / "trace.jsonl"
    trace_records = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    trace_shots = {t["tag"]: t for t in trace_records if t.get("type") == "screenshot"}
    trace_ok = True
    for s in manifest["shots"]:
        t = trace_shots.get(s["tag"])
        if t is None or t.get("png_sha256") != s["png_sha256"] or t.get("width") != s["width"] or t.get("height") != s["height"]:
            trace_ok = False
    env = json.loads((bundle / "env.json").read_text(encoding="utf-8-sig"))
    summary = {
        "bundle": str(bundle.relative_to(REPO)).replace("\\", "/") if bundle.is_relative_to(REPO) else str(bundle),
        "manifest_sha256": sha256_file(manifest_path),
        "trace_sha256": sha256_file(trace_path),
        "trace_records": len(trace_records),
        "trace_screenshots": len(trace_shots),
        "trace_has_session_end": any(t.get("type") == "session_end" for t in trace_records),
        "shot_count": len(rows),
        "png_bytes_total": sum(r["bytes"] for r in rows),
        "all_sha_verified": all(r["sha_matches_manifest"] and r["sha_matches_sidecar"]
                                and r["b64_sha256_matches_manifest"] and r["dims_match_manifest"] for r in rows),
        "all_trace_sha_verified": trace_ok,
        "exe_sha256": env.get("exe_sha256"),
        "exe_sha_ok": env.get("exe_sha256") == ORIG_EXE_SHA,
        "game_args": env.get("game_args"),
        "fresh_userdata": env.get("fresh_userdata"),
        "capture_method": env.get("capture_method"),
        "screen": env.get("screen"),
        "captured_utc": env.get("captured_utc"),
        "shots": rows,
    }
    if trace_expected_screenshots is not None:
        summary["expected_screenshots_ok"] = len(trace_shots) == trace_expected_screenshots
    return shots, summary


def analyze_original(orig960_dir: Path, orig1280_dir: Path) -> dict:
    o960, s960 = decode_bundle(orig960_dir)
    o1280, s1280 = decode_bundle(orig1280_dir, trace_expected_screenshots=14)
    self_rows = []
    for tag, fresh_name, orig_name, scenario, note in PAIRS:
        f = o1280[fresh_name]
        row = {
            "tag": tag, "fresh_1280": fresh_name, "orig_960": orig_name,
            "candidate_scenario": scenario, "state_note": note,
            "fresh_1280_sha256": f["sha256"],
        }
        if orig_name is not None:
            o = o960[orig_name]
            o960_rgb, o1280_rgb = o["rgb"], f["rgb"]
            assert o960_rgb.shape == (FRAME_H, FRAME_W, 3)
            assert o1280_rgb.shape == (720, 1280, 3)
            fm9 = frame_masks(o960_rgb)
            fm12 = frame_masks(o1280_rgb)
            row["original_self_1280down_vs_960"] = compare(o960_rgb, downscale(o1280_rgb))
            row["orig960_masks"] = fm9
            row["orig1280_masks"] = fm12
            row["orig_area_ratio_1280_over_960"] = area_ratio(fm12, fm9)
            row["orig_bbox_deltas_960_vs_1280"] = bbox_deltas(fm9, fm12)
            row["orig_bbox_max_delta"] = bbox_deltas(fm9, fm12)["max"]
            row["orig_color_bbox_max_delta"] = color_bbox_max_delta(fm9, fm12)
            if tag == "p14_difficulty":
                claimed = o960[CLAIMED_960_FOR_P14]
                row["label_check"] = {
                    "claimed_960": CLAIMED_960_FOR_P14,
                    "mae_vs_claimed_960": compare(claimed["rgb"], downscale(o1280_rgb))["mae"],
                    "ssim_vs_claimed_960": compare(claimed["rgb"], downscale(o1280_rgb))["ssim_gray"],
                    "claimed_960_sha256": claimed["sha256"],
                }
        else:
            row["note"] = "no committed 960x540 original for this state"
            row["fresh_state_masks"] = frame_masks(f["rgb"])
        self_rows.append(row)

    # heading probe
    heading = {"original_960": {}, "original_1280": {}, "candidate": {}}
    for name, fn in HEADING_ORIG.items():
        heading["original_960"][name] = heading_probe(o960[fn]["rgb"])
    for name, fn in HEADING_FRESH.items():
        heading["original_1280"][name] = heading_probe(o1280[fn]["rgb"])
    # heading scale ratios original 1280/960
    for name in ("settings_general", "settings_sound", "settings_language"):
        a = heading["original_960"][name]["size_px"]
        b = heading["original_1280"][name]["size_px"]
        heading.setdefault("original_px_ratio_1280_over_960", {})[name] = [
            round(b[0] / a[0], 4), round(b[1] / a[1], 4)]

    return {
        "bundle_960": s960,
        "bundle_1280": s1280,
        "original_self_consistency": self_rows,
        "heading_probe": heading,
        "_frames": {"o960": o960, "o1280": o1280},
    }


def analyze_candidate(cand_root: Path, headings: dict) -> tuple[dict, dict]:
    s = json.loads((cand_root / "render_summary.json").read_text(encoding="utf-8"))
    scenarios = list(s["scenarios"])
    viewports = [tuple(v) for v in s["viewports"]]
    extra_viewports = [tuple(v) for v in s.get("extra_viewports", [])]
    extra_scenarios = list(s.get("extra_scenarios", []))
    frames = {}
    frame_rows = []
    fnv_all = True
    for vp in viewports:
        d = cand_root / f"{vp[0]}x{vp[1]}"
        for sc in scenarios:
            png_p = d / f"{sc}.png"
            js_p = d / f"{sc}.json"
            rgb = load_rgb(png_p)
            js = json.loads(js_p.read_text(encoding="utf-8"))
            assert [rgb.shape[1], rgb.shape[0]] == list(vp), (sc, vp, rgb.shape)
            assert js.get("viewport") == list(vp)
            calc = fnv1a64_rgba_opaque(rgb)
            fnv_calc = f"0x{calc:016X}"
            fnv_ok = fnv_calc == js.get("fnv1a64")
            fnv_all = fnv_all and fnv_ok
            frames[(vp, sc)] = {"rgb": rgb, "masks": frame_masks(rgb), "json": js}
            st = js.get("stats", {})
            frame_rows.append({
                "scenario": sc, "viewport": f"{vp[0]}x{vp[1]}",
                "png_sha256": sha256_file(png_p), "png_bytes": png_p.stat().st_size,
                "fnv1a64_sidecar": js.get("fnv1a64"), "fnv1a64_recomputed": fnv_calc,
                "fnv_match": fnv_ok, "draw_calls": js.get("draw_calls"),
                "glyph_quads": st.get("glyph_quads"), "texture_quads": st.get("texture_quads"),
                "solid_quads": st.get("solid_quads"),
                "text_missing_glyphs": st.get("text_missing_glyphs"),
                "glyph_page_failures": st.get("glyph_page_failures"),
                "unresolved": st.get("unresolved"),
            })
    # cross-viewport stat invariance
    stat_keys = ("draw_calls", "glyph_quads", "texture_quads", "solid_quads",
                 "text_missing_glyphs", "unresolved", "glyph_page_failures")
    cross_diffs = []
    for sc in scenarios:
        ref_row = next(r for r in frame_rows if r["scenario"] == sc and r["viewport"] == f"{viewports[0][0]}x{viewports[0][1]}")
        for vp in viewports[1:]:
            row = next(r for r in frame_rows if r["scenario"] == sc and r["viewport"] == f"{vp[0]}x{vp[1]}")
            for k in stat_keys:
                if row[k] != ref_row[k]:
                    cross_diffs.append({"scenario": sc, "viewport": f"{vp[0]}x{vp[1]}", "key": k,
                                        "value": row[k], "ref_960": ref_row[k]})

    # candidate self-scaling metrics
    self_rows = []
    for sc in scenarios:
        ref = frames[(viewports[0], sc)]
        row = {
            "scenario": sc,
            "metrics_vs_960": {},
            "bbox_delta_color_masks_vs_960": {},
            "bbox_delta_all_masks_vs_960": {},
            "masks_960": ref["masks"],
        }
        for vp in viewports[1:]:
            key = f"{vp[0]}x{vp[1]}"
            cur = frames[(vp, sc)]
            row["metrics_vs_960"][key] = compare(ref["rgb"], downscale(cur["rgb"]))
            row["bbox_delta_color_masks_vs_960"][key] = color_bbox_max_delta(ref["masks"], cur["masks"])
            row["bbox_delta_all_masks_vs_960"][key] = bbox_deltas(ref["masks"], cur["masks"])["max"]
            if vp == (1280, 720):
                row["masks_1280"] = cur["masks"]
                row["area_ratio_1280_over_960"] = area_ratio(cur["masks"], ref["masks"])
        self_rows.append(row)

    # summary stats across scenarios per viewport
    self_summary = {}
    for vp in viewports[1:]:
        key = f"{vp[0]}x{vp[1]}"
        maes = [r["metrics_vs_960"][key]["mae"] for r in self_rows]
        ssims = [r["metrics_vs_960"][key]["ssim_gray"] for r in self_rows]
        gt8 = [r["metrics_vs_960"][key]["pct_gt8"] for r in self_rows]
        worst_mae = max(self_rows, key=lambda r: r["metrics_vs_960"][key]["mae"])["scenario"]
        worst_ssim = min(self_rows, key=lambda r: r["metrics_vs_960"][key]["ssim_gray"])["scenario"]
        self_summary[key] = {
            "mae_min": min(maes), "mae_max": max(maes), "mae_mean": round(float(np.mean(maes)), 4),
            "ssim_min": min(ssims), "ssim_max": max(ssims), "pct_gt8_max": max(gt8),
            "worst_mae_scenario": worst_mae, "worst_ssim_scenario": worst_ssim,
        }
    # heading probe for candidate
    for vp in viewports:
        key = f"{vp[0]}x{vp[1]}"
        headings["candidate"][key] = {
            name: heading_probe(frames[(vp, sc)]["rgb"]) for name, sc in HEADING_CAND.items()
        }

    # extra aspect letterbox check (outside the Fit content rect must be pure black)
    extra_rows = []
    for vp in extra_viewports:
        w, h = vp
        scale = min(w / 1920.0, h / 1080.0)
        cw, ch = 1920.0 * scale, 1080.0 * scale
        ox, oy = (w - cw) / 2.0, (h - ch) / 2.0
        rect = [round(ox, 3), round(oy, 3), round(ox + cw, 3), round(oy + ch, 3)]
        x0, y0, x1, y1 = int(round(ox)), int(round(oy)), int(round(ox + cw)), int(round(oy + ch))
        d = cand_root / f"{w}x{h}"
        for sc in extra_scenarios:
            png_p = d / f"{sc}.png"
            js_p = d / f"{sc}.json"
            rgb = load_rgb(png_p)
            js = json.loads(js_p.read_text(encoding="utf-8"))
            assert [rgb.shape[1], rgb.shape[0]] == [w, h]
            calc = fnv1a64_rgba_opaque(rgb)
            fnv_ok = f"0x{calc:016X}" == js.get("fnv1a64")
            # also record in frame rows? keep extra rows separate with hash+fnv
            outside_mask = np.ones((h, w), dtype=bool)
            outside_mask[y0:y1, x0:x1] = False
            clear_color = [int(v) for v in rgb[outside_mask][0]]
            nz = np.any(rgb != np.array(clear_color, dtype=np.uint8), axis=2)
            outside_nonclear = int((nz & outside_mask).sum())
            ys, xs = np.nonzero(nz)
            bbox = [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)] if len(xs) else None
            outside_unique = int(len(np.unique(rgb[outside_mask].reshape(-1, 3), axis=0)))
            extra_rows.append({
                "viewport": f"{w}x{h}", "scenario": sc,
                "png_sha256": sha256_file(png_p), "png_bytes": png_p.stat().st_size,
                "fnv_match": fnv_ok, "fnv1a64_sidecar": js.get("fnv1a64"),
                "clear_color": clear_color,
                "outside_region_unique_colors": outside_unique,
                "expected_content_rect": rect,
                "expected_content_rect_px": [x0, y0, x1, y1],
                "content_bbox_px": bbox,
                "outside_nonclear_pixels": outside_nonclear,
                "ok": bool(outside_nonclear == 0 and outside_unique == 1),
            })
            fnv_all = fnv_all and fnv_ok

    return {
        "render_root_inputs": {
            "render_summary_sha256": sha256_file(cand_root / "render_summary.json"),
            "scenarios": scenarios, "viewports": [list(v) for v in viewports],
            "extra_viewports": [list(v) for v in extra_viewports],
            "extra_scenarios": extra_scenarios,
            "rendered": s.get("rendered"), "fails": s.get("fails"),
        },
        "frames_16_9_count": len(frame_rows),
        "extra_frames_count": len(extra_rows),
        "all_fnv_match": fnv_all,
        "cross_resolution_stat_diffs": cross_diffs,
        "frames": frame_rows,
        "extra_aspect": extra_rows,
        "self_scaling": self_rows,
        "self_scaling_summary": self_summary,
        "_frames": frames,
    }


def analyze_cross(orig: dict, cand: dict) -> list:
    o960 = orig["_frames"]["o960"]
    o1280 = orig["_frames"]["o1280"]
    cfr = cand["_frames"]
    rows = []
    for tag, fresh_name, orig_name, scenario, note in PAIRS:
        if scenario is None or orig_name is None:
            continue
        o9 = o960[orig_name]["rgb"]
        o12 = o1280[fresh_name]["rgb"]
        c9 = cfr[((960, 540), scenario)]["rgb"]
        c12 = cfr[((1280, 720), scenario)]["rgb"]
        row = {
            "tag": tag, "fresh_1280": fresh_name, "orig_960": orig_name,
            "scenario": scenario,
            "orig960_vs_cand960": compare(o9, c9),
            "orig1280_vs_cand1280": compare(o12, c12),
            "orig1280down_vs_cand960": compare(downscale(o12), c9),
            "orig960_vs_cand1280down": compare(o9, downscale(c12)),
        }
        om9, om12 = frame_masks(o9), frame_masks(o12)
        cm9 = cfr[((960, 540), scenario)]["masks"]
        cm12 = cfr[((1280, 720), scenario)]["masks"]
        row["layout_bbox_deltas"] = {
            "cand960_vs_orig960": bbox_deltas(cm9, om9),
            "cand1280_vs_orig1280": bbox_deltas(cm12, om12),
        }
        rows.append(row)
    return rows


def build_doc(orig960_dir: Path, orig1280_dir: Path, cand_root: Path | None) -> dict:
    orig = analyze_original(orig960_dir, orig1280_dir)
    headings = orig.pop("heading_probe")
    doc = {
        "schema": "dgps4.par05.agent25.p05e_scaling/2",
        "generated_by": "tools/ui/p05e_scaling_analysis.py",
        "inputs": {
            "original_exe_sha256": ORIG_EXE_SHA,
            "original_960_bundle": "analysis/rev/captures/p49/boot_title (committed .b64 shots, sha256 verified)",
            "original_1280_bundle": "analysis/rev/captures/p49/boot_title_1280 (fresh WARP screen captures, 14 shots, sha256 verified)",
            "candidate_commit": "origin/agent-2/p95 @ 2c594d427ecd8ce812937b0572227aa940326d69",
            "candidate_binary": "dg_ui_real_flow_demo host build (build_par05_a25), generated render root passed via --cand-root",
            "candidate_design_space": "1920x1080, ScaleMode::Fit (src/ui/runtime/ui_layout_engine.cpp ViewTransform)",
            "original_ui_scale_rule": "UIScaleRule=Custom, CustomScalingRuleClass=/Script/Bacchus.BCS_DPICustomScalingRule (analysis/gameplay/boot_sequence.json)",
            "uniform_area_ratio_1280_over_960": round(UNIFORM_AREA_1280_960, 4),
            "uniform_area_ratio_1920_over_960": 4.0,
            "uniform_area_ratio_2560_over_960": round((2560 / 960.0) ** 2, 4),
        },
        "original_bundle_960": orig["bundle_960"],
        "original_bundle_1280": orig["bundle_1280"],
        "original_self_consistency": orig["original_self_consistency"],
        "heading_probe": headings,
    }
    if cand_root is not None:
        cand = analyze_candidate(cand_root, headings)
        cross = analyze_cross(orig, cand)
        frames = cand.pop("_frames")
        doc["candidate"] = cand
        doc["cross_original_vs_candidate"] = cross
        doc["heading_probe"] = headings
    else:
        doc["candidate"] = None
        doc["cross_original_vs_candidate"] = []
    return doc


def build_summary(doc: dict) -> dict:
    """Computed high-level summary + verdicts (no invented numbers)."""
    s = {}
    osc = doc["original_self_consistency"]
    mapped = [r for r in osc if "original_self_1280down_vs_960" in r]
    s["original_self_pairs"] = len(mapped)
    s["original_self_mae_range"] = [min(r["original_self_1280down_vs_960"]["mae"] for r in mapped),
                                    max(r["original_self_1280down_vs_960"]["mae"] for r in mapped)]
    s["original_self_ssim_range"] = [min(r["original_self_1280down_vs_960"]["ssim_gray"] for r in mapped),
                                     max(r["original_self_1280down_vs_960"]["ssim_gray"] for r in mapped)]
    s["original_anchor_color_max_delta_by_pair"] = {
        r["tag"]: r.get("orig_color_bbox_max_delta") for r in mapped}
    cand = doc.get("candidate")
    if cand:
        s["candidate_all_fnv_match"] = cand["all_fnv_match"]
        s["candidate_cross_resolution_stat_diffs"] = len(cand["cross_resolution_stat_diffs"])
        s["candidate_self_scaling_summary"] = cand["self_scaling_summary"]
        s["candidate_extra_aspect_all_ok"] = all(r["ok"] for r in cand["extra_aspect"])
        s["candidate_extra_aspect_frames"] = len(cand["extra_aspect"])
        xrows = doc["cross_original_vs_candidate"]
        seen = {}
        for r in xrows:
            if r["scenario"] in seen:
                continue
            seen[r["scenario"]] = {
                "tag": r["tag"],
                "orig960_vs_cand960": r["orig960_vs_cand960"],
                "orig1280_vs_cand1280": r["orig1280_vs_cand1280"],
            }
        s["cross_unique_scenarios"] = seen
        s["cross_mae_960_range"] = [min(r["orig960_vs_cand960"]["mae"] for r in xrows),
                                    max(r["orig960_vs_cand960"]["mae"] for r in xrows)]
        s["cross_mae_1280_range"] = [min(r["orig1280_vs_cand1280"]["mae"] for r in xrows),
                                     max(r["orig1280_vs_cand1280"]["mae"] for r in xrows)]
        s["cross_ssim_960_range"] = [min(r["orig960_vs_cand960"]["ssim_gray"] for r in xrows),
                                     max(r["orig960_vs_cand960"]["ssim_gray"] for r in xrows)]
    h = doc["heading_probe"]
    def hd(bucket, name, key):
        b = bucket.get(name, {}).get("bbox_norm")
        return b[key] if b else None
    s["heading_settling"] = {}
    for label, bucket in (("original_960", h["original_960"]), ("original_1280", h["original_1280"]),
                          ("candidate_960", h["candidate"].get("960x540", {})),
                          ("candidate_1280", h["candidate"].get("1280x720", {}))):
        b = bucket.get("settings_general", {}).get("bbox_norm")
        px = bucket.get("settings_general", {}).get("size_px")
        s["heading_settling"][label] = {"bbox_norm": b, "size_px": px}
    return s


def fmt_table(doc: dict) -> str:
    L = []
    L.append("P05-E original 1280x720 captures + resolution/scaling parity (agent-25 helper, par05)")
    L.append("")
    b12 = doc["original_bundle_1280"]
    L.append(f"original 1280 bundle: {b12['shot_count']} shots, sha_verified={b12['all_sha_verified']}, "
             f"trace_sha_verified={b12['all_trace_sha_verified']}, trace_screenshots={b12['trace_screenshots']}, "
             f"session_end={b12['trace_has_session_end']}, exe_sha_ok={b12['exe_sha_ok']}")
    L.append(f"args: {b12['game_args']}")
    L.append("")
    L.append("Original self-consistency (fresh 1280x720 -> downscaled -> vs committed 960x540):")
    L.append(f"{'fresh1280':30s} {'orig960':34s} {'MAE':>7s} {'SSIM':>7s} {'>8%':>6s} bboxDelta")
    for r in doc["original_self_consistency"]:
        if "original_self_1280down_vs_960" in r:
            c = r["original_self_1280down_vs_960"]
            L.append(f"{r['fresh_1280']:30s} {r['orig_960']:34s} {c['mae']:7.2f} {c['ssim_gray']:7.4f} "
                     f"{c['pct_gt8']:6.2f} color={str(r['orig_color_bbox_max_delta']):>8s} all={str(r['orig_bbox_max_delta']):>8s}")
        else:
            L.append(f"{r['fresh_1280']:30s} (no committed 960 counterpart)")
    p14 = next(r for r in doc["original_self_consistency"] if r["tag"] == "p14_difficulty")
    L.append(f"p14 label check: matched 009_08_settings_language MAE={p14['original_self_1280down_vs_960']['mae']} "
             f"vs claimed 011_10_difficulty MAE={p14['label_check']['mae_vs_claimed_960']}")
    L.append("")
    h = doc["heading_probe"]
    L.append("Green heading bbox (normalized x0,y0,x1,y1; pixel size) for Settings('SETTINGS'):")
    for label, bucket, name in (("orig960", h["original_960"], "settings_general"),
                                ("orig1280", h["original_1280"], "settings_general")):
        e = bucket[name]
        L.append(f"  {label:10s} {name:16s} {e['bbox_norm']} {e['size_px']}")
    if h.get("candidate"):
        for vp in ("960x540", "1280x720", "1920x1080", "2560x1440"):
            e = h["candidate"][vp]["settings_general"]
            L.append(f"  cand {vp:9s} settings_basic   {e['bbox_norm']} {e['size_px']}")
    L.append("")
    cand = doc.get("candidate")
    if cand:
        L.append(f"candidate frames verified: {cand['frames_16_9_count']} (16:9) + {cand['extra_frames_count']} (extra aspect), "
                 f"all_fnv_match={cand['all_fnv_match']}, cross-res stat diffs={len(cand['cross_resolution_stat_diffs'])}")
        L.append("Candidate self-scaling (downscaled to 960x540 vs native 960):")
        L.append(f"{'scenario':26s} {'1280 MAE':>8s} {'SSIM':>7s} {'>8%':>6s} {'bboxD':>7s} | {'1920 MAE':>8s} {'bboxD':>7s} | {'2560 MAE':>8s} {'bboxD':>7s}")
        for r in cand["self_scaling"]:
            m = r["metrics_vs_960"]; b = r["bbox_delta_color_masks_vs_960"]
            L.append(f"{r['scenario']:26s} {m['1280x720']['mae']:8.4f} {m['1280x720']['ssim_gray']:7.4f} "
                     f"{m['1280x720']['pct_gt8']:6.2f} {str(b['1280x720']):>7s} | "
                     f"{m['1920x1080']['mae']:8.4f} {str(b['1920x1080']):>7s} | "
                     f"{m['2560x1440']['mae']:8.4f} {str(b['2560x1440']):>7s}")
        L.append("self-scaling summary: " + json.dumps(cand["self_scaling_summary"]))
        L.append("extra-aspect letterbox: " + ("ALL OK" if all(r["ok"] for r in cand["extra_aspect"]) else "FAIL")
                 + f" ({len(cand['extra_aspect'])} frames, outside_nonclear max="
                 + str(max(r["outside_nonclear_pixels"] for r in cand["extra_aspect"])) + ")")
        L.append("")
        L.append("Cross original-vs-port at same resolution and cross-resolution:")
        L.append(f"{'tag':22s} {'scenario':18s} {'960 MAE':>8s} {'SSIM':>7s} {'1280 MAE':>8s} {'SSIM':>7s} {'o12d-c9':>8s} {'o9-c12d':>8s}")
        for r in doc["cross_original_vs_candidate"]:
            L.append(f"{r['tag']:22s} {r['scenario']:18s} {r['orig960_vs_cand960']['mae']:8.2f} "
                     f"{r['orig960_vs_cand960']['ssim_gray']:7.4f} {r['orig1280_vs_cand1280']['mae']:8.2f} "
                     f"{r['orig1280_vs_cand1280']['ssim_gray']:7.4f} {r['orig1280down_vs_cand960']['mae']:8.2f} "
                     f"{r['orig960_vs_cand1280down']['mae']:8.2f}")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig960-bundle", default=str(DEFAULT_ORIG960))
    ap.add_argument("--orig1280-bundle", default=str(DEFAULT_ORIG1280))
    ap.add_argument("--cand-root", help="candidate render root (contains render_summary.json and <WxH>/<scenario>.png/.json)")
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--txt-out")
    ap.add_argument("--check", action="store_true", help="verify existing --json-out equals recomputed JSON")
    args = ap.parse_args(argv)
    doc = build_doc(Path(args.orig960_bundle), Path(args.orig1280_bundle),
                    Path(args.cand_root) if args.cand_root else None)
    doc["summary"] = build_summary(doc)
    text = json.dumps(doc, indent=1, sort_keys=True) + "\n"
    outp = Path(args.json_out)
    if args.check:
        cur = outp.read_text(encoding="utf-8")
        same = cur == text
        print("p05e_scaling_analysis --check:", "PASS" if same else "MISMATCH", outp)
        return 0 if same else 1
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(text, encoding="utf-8", newline="\n")
    table = fmt_table(doc)
    if args.txt_out:
        Path(args.txt_out).write_text(table, encoding="utf-8", newline="\n")
    print(table)
    return 0


if __name__ == "__main__":
    sys.exit(main())
