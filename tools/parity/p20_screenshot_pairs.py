#!/usr/bin/env python3
"""Original p02 curated shots vs p18 host UI captures: honest pair manifest.

Builds ``analysis/parity/p20_screenshot_pairs.json`` (schema
``dgps4.p20_screenshot_pairs/1``) comparing the 15 curated p02 original
screenshots in ``analysis/rev/captures/shots`` with the matching p18 host UI
flow captures rendered by ``dg_ui_real_flow_demo`` (960x540, host v0).
Only stdlib + the existing repo tools (``tools/parity/dgimage.py`` and
``tools/parity/imgdiff.py``) are used.

What the comparison is and is not
---------------------------------
* The original p02 shots are full 960x540 shipping-game frames (3D bar scene,
  video/mascot/CG backdrops, live HUD, dialogue, etc.).
* The p18 host captures are real-asset UI widget-stack renders on a flat
  0x101018FF clear matte; they intentionally contain no game background.
* Byte identity is therefore not expected (0/15 pairs).  The manifest records
  sha256/bytes/dimensions for both sides, native 960x540 pixel metrics,
  imgdiff default-profile metrics, matte classification derived from the
  p18 black/white clear captures, and explicit scope gaps per pair.

It also audits the committed p18 capture evidence JSON hashes across all 28
golden frames + 5 flow sequences against the fresh capture directory.  The
committed ``json_sha256`` values were produced by an MSVC STL build whose
``std::unordered_map`` iteration order differs from GCC libstdc++; all 28+5
PNG sha256/bytes and all semantic fields match, and reordering only the
``states`` object keys reproduces every committed ``json_sha256``.

Usage (from the repo root)::

  python tools/parity/p20_screenshot_pairs.py build ^
      --host-dir C:/dgps4-cache/p18/golden ^
      --out analysis/parity/p20_screenshot_pairs.json

The host capture directory is not committed (game assets / artifact budget);
it is the output of ``tools/ui/p18_capture_evidence.py run`` (or an equivalent
capture_all run on the staged bundle + font atlas pages).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

PARITY_DIR = Path(__file__).resolve().parent
REPO_ROOT = PARITY_DIR.parent.parent
for _p in (str(PARITY_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import dgimage  # noqa: E402

SCHEMA = "dgps4.p20_screenshot_pairs/1"
TOOL_NAME = "tools/parity/p20_screenshot_pairs.py"
TOOL_VERSION = "1.0"
CLEAR_DEFAULT_HEX = "0x101018FF"
FRAME_W = 960
FRAME_H = 540

# MSVC STL (cl.exe 19.44) std::unordered_map iteration order for the 16
# UiFlowRuntime state keys after load_bindings_json's state_.clear() + insert.
# Reproduced independently with cl 19.44.35230; committed p18 evidence matches
# this order in all 33 capture JSONs (28 golden frames + 5 flow sequences).
MSVC_STATE_KEY_ORDER = [
    "blocks_game_menu",
    "challenge_unlocked",
    "choice_context",
    "choice_outcome",
    "comic_skip_armed",
    "confirm_context",
    "difficulty",
    "difficulty_selected",
    "game_over_choice",
    "has_challenge_save",
    "has_save",
    "quit_requested",
    "language_confirmed",
    "reset_progress",
    "settings_page",
    "tips_page",
]

# Pairing table mirrors the 15 p02/host pairs recorded by p18
# (analysis/ui/runtime/p18_capture_evidence.json).  The p18 mapping label is
# read from the committed evidence; expected_mapping here is only a guard.
PAIR_DEFS = [
    {
        "id": "title_default",
        "scenario": "title_default",
        "reference": "006_video_05.png",
        "expected_mapping": "aligned",
        "assessment": (
            "Title menu UI in the default no-save state (New Game focused, "
            "Continue/Delete disabled); original is a full title frame with the "
            "live video/candle backdrop that the flat-clear host capture omits."
        ),
    },
    {
        "id": "title_has_save",
        "scenario": "title_has_save",
        "reference": "139_title_after_save_b.png",
        "expected_mapping": "aligned",
        "assessment": (
            "Title menu UI with has_save=true (Continue/Delete enabled) matching "
            "the reference menu state; the original's title video/candle backdrop "
            "is absent from the flat-clear host capture."
        ),
    },
    {
        "id": "language_select",
        "scenario": "language_select",
        "reference": "002_probe_02.png",
        "expected_mapping": "aligned",
        "assessment": (
            "First-run language-selection widget stack (15 language buttons + "
            "Confirm) is present; the original also shows the mascot CG backdrop "
            "behind the UI, absent from the host capture."
        ),
    },
    {
        "id": "difficulty_select",
        "scenario": "difficulty_select",
        "reference": "014_after_newgame_click.png",
        "expected_mapping": "aligned",
        "assessment": (
            "Difficulty-selection card UI over the new-game flow is present; the "
            "original composites the same widget over the game background, which "
            "the host clear-matte capture omits."
        ),
    },
    {
        "id": "settings_basic",
        "scenario": "settings_basic",
        "reference": "010_settings_from_title.png",
        "expected_mapping": "aligned",
        "assessment": (
            "Settings General tab widget stack rendered on flat clear; original "
            "includes the dimmed title-screen backdrop behind the settings panel."
        ),
    },
    {
        "id": "settings_ingame",
        "scenario": "settings_basic",
        "reference": "129_ingame_settings2.png",
        "expected_mapping": "aligned",
        "assessment": (
            "Same host settings_basic General-tab capture reused for the in-game "
            "reference; original sits over the live bar scene/HUD backdrop, which "
            "the host capture does not include."
        ),
    },
    {
        "id": "settings_language",
        "scenario": "settings_language",
        "reference": "012_settings_language.png",
        "expected_mapping": "aligned",
        "assessment": (
            "Settings Language tab with the 15 language buttons is present; the "
            "original includes the dimmed settings backdrop behind the panel, "
            "absent from the host flat-clear capture."
        ),
    },
    {
        "id": "pause_menu",
        "scenario": "game_menu",
        "reference": "127_ingame_pause4.png",
        "expected_mapping": "aligned",
        "assessment": (
            "In-game pause menu widget stack over the recovered HUD; original "
            "shows the pause menu over a blurred live bar scene and live HUD "
            "widgets that the host UI-layer capture does not render."
        ),
    },
    {
        "id": "pause_title_confirm",
        "scenario": "game_menu_title_confirm",
        "reference": "137_to_title_dlg_b.png",
        "expected_mapping": "aligned",
        "assessment": (
            "Return-to-title confirmation dialog UI with YES/NO focus state is "
            "present; original confirmation overlays the pause menu and live "
            "scene/gameplay backdrop, absent from the host capture."
        ),
    },
    {
        "id": "main_hud",
        "scenario": "main_hud",
        "reference": "057_bar_idle_1.png",
        "expected_mapping": "aligned_partial",
        "assessment": (
            "Host captures the main in-game HUD root widget stack only; the "
            "original full round screen includes the 3D bar scene, mascot, hand "
            "cards, dialogue and sub-widgets not rendered by this scenario."
        ),
    },
    {
        "id": "bar_hud",
        "scenario": "bar_hud",
        "reference": "057_bar_idle_1.png",
        "expected_mapping": "aligned_partial",
        "assessment": (
            "Host captures the bar round HUD stack (WB_MainGame + "
            "WB_MainGame_Board score strip); the original frame is dominated by "
            "the absent 3D bar scene, cards and character/dialogue composites."
        ),
    },
    {
        "id": "drink_result",
        "scenario": "drink_result",
        "reference": "086_drink_choose_mid.png",
        "expected_mapping": "aligned_partial",
        "assessment": (
            "Host captures the drink-result panel with one revealed player slot "
            "over the HUD; the original is a full composite including the 3D "
            "glasses, mascot and board scene, absent from the host capture."
        ),
    },
    {
        "id": "search_mode",
        "scenario": "search_mode",
        "reference": "152_search_talk_d1.png",
        "expected_mapping": "mismatch",
        "assessment": (
            "Documented pairing mismatch: original 152_search_talk_d1.png is a "
            "search-mode Fam dialogue scene with character art, while the host "
            "scenario renders only the WB_SearchMode HUD widget stack."
        ),
    },
    {
        "id": "search_banner",
        "scenario": "search_level_round_banner",
        "reference": "142_continue_load3.png",
        "expected_mapping": "aligned_partial",
        "assessment": (
            "Host renders the search/load Level-Round banner with the In "
            "animation sampled; the original is the full loaded-save bar frame "
            "containing the banner over the 3D scene and rest of the HUD."
        ),
    },
    {
        "id": "game_over",
        "scenario": "game_over",
        "reference": "121_after_level_ok2.png",
        "expected_mapping": "mismatch",
        "assessment": (
            "Documented pairing mismatch: original 121_after_level_ok2.png is "
            "the level-up result composite (WB_SoulResult + gauge), not the "
            "game-over overlay WB_GameOver rendered by the host scenario."
        ),
    },
]


# ---------------------------------------------------------------------------
# Small deterministic helpers
# ---------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path) -> Any:
    with io.open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, obj: Any) -> bytes:
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    data = text.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    return data


def _r(x: Optional[float], nd: int = 6) -> Optional[float]:
    if x is None:
        return None
    return round(float(x), nd)


def _sha_if_file(path: Path) -> Optional[str]:
    return sha256_file(path) if path.is_file() else None


def _bytes_if_file(path: Path) -> Optional[int]:
    return path.stat().st_size if path.is_file() else None


# ---------------------------------------------------------------------------
# Pixel / matte metrics
# ---------------------------------------------------------------------------

def native_pixel_metrics(ref_rgb: bytes, host_rgb: bytes) -> Dict[str, Any]:
    """Direct per-pixel metrics at native 960x540 (no resampling/filtering)."""
    if len(ref_rgb) != len(host_rgb) or len(ref_rgb) % 3 != 0:
        raise ValueError("RGB buffers must have equal length divisible by 3")
    n = len(ref_rgb) // 3
    if n == 0:
        raise ValueError("empty RGB buffers")
    total_abs = 0
    sum_sq = 0
    max_abs = 0
    identical = 0
    gt0 = 0
    gt4 = 0
    gt16 = 0
    sx = sy = sxx = syy = sxy = 0.0
    sum_y_ref = 0.0
    sum_y_host = 0.0
    for i in range(n):
        j = 3 * i
        rr = ref_rgb[j]
        rg = ref_rgb[j + 1]
        rb = ref_rgb[j + 2]
        hr = host_rgb[j]
        hg = host_rgb[j + 1]
        hb = host_rgb[j + 2]
        dr = hr - rr
        if dr < 0:
            dr = -dr
        dg = hg - rg
        if dg < 0:
            dg = -dg
        db = hb - rb
        if db < 0:
            db = -db
        dmax = dr if dr >= dg else dg
        if db > dmax:
            dmax = db
        total_abs += dr + dg + db
        sum_sq += dr * dr + dg * dg + db * db
        if dmax > max_abs:
            max_abs = dmax
        if dmax == 0:
            identical += 1
        else:
            gt0 += 1
            if dmax > 4:
                gt4 += 1
                if dmax > 16:
                    gt16 += 1
        # Integer-weighted luma in 0..255000 units (avoids extra float divides).
        yr = 299 * rr + 587 * rg + 114 * rb
        yh = 299 * hr + 587 * hg + 114 * hb
        sum_y_ref += yr
        sum_y_host += yh
        sx += yr
        sy += yh
        sxx += float(yr) * yr
        syy += float(yh) * yh
        sxy += float(yr) * yh
    mae = total_abs / (3.0 * n)
    mse = sum_sq / (3.0 * n)
    rmse = math.sqrt(mse)
    psnr = None if mse <= 0.0 else 10.0 * math.log10((255.0 * 255.0) / mse)
    vx = n * sxx - sx * sx
    vy = n * syy - sy * sy
    if vx <= 1e-9 or vy <= 1e-9:
        pearson = None
    else:
        pearson = (n * sxy - sx * sy) / math.sqrt(vx * vy)
    return {
        "pixel_count": n,
        "channel_count": 3 * n,
        "mae_rgb": _r(mae),
        "rmse_rgb": _r(rmse),
        "psnr_db": _r(psnr),
        "max_abs_diff": int(max_abs),
        "identical_pixels": int(identical),
        "identical_pixel_fraction": _r(identical / n),
        "changed_pixel_fraction_gt0": _r(gt0 / n),
        "changed_pixel_fraction_gt4": _r(gt4 / n),
        "changed_pixel_fraction_gt16": _r(gt16 / n),
        "luma_pearson": _r(pearson),
        "mean_luma_ref_0_255": _r(sum_y_ref / (1000.0 * n)),
        "mean_luma_host_0_255": _r(sum_y_host / (1000.0 * n)),
    }


def matte_from_clears(
    black_rgb: bytes, white_rgb: bytes, width: int, height: int
) -> Dict[str, Any]:
    """Classify host UI pixels from black/white clear renders.

    Source-over relation: a pixel where black and white clears produce the same
    colour is opaque UI (class 1); where the colour changes by the full clear
    delta is transparent background (class 0 = none); otherwise translucent
    (class 2).  Matches the p18 evidence convention.
    """
    n = width * height
    if len(black_rgb) != 3 * n or len(white_rgb) != 3 * n:
        raise ValueError("clear buffers do not match width*height*3")
    counts = [0, 0, 0]
    spread_gt2 = 0
    min_x, min_y = width, height
    max_x, max_y = -1, -1
    for i in range(n):
        j = 3 * i
        dr = white_rgb[j] - black_rgb[j]
        dg = white_rgb[j + 1] - black_rgb[j + 1]
        db = white_rgb[j + 2] - black_rgb[j + 2]
        dmin = dr if dr <= dg else dg
        if db < dmin:
            dmin = db
        dmax = dr if dr >= dg else dg
        if db > dmax:
            dmax = db
        if dmax - dmin > 2:
            spread_gt2 += 1
        total = dr + dg + db
        if total >= 3 * 254:
            k = 0
        elif total <= 3 * 2:
            k = 1
        else:
            k = 2
        counts[k] += 1
        if k != 0:
            x = i % width
            y = i // width
            if x < min_x:
                min_x = x
            if x > max_x:
                max_x = x
            if y < min_y:
                min_y = y
            if y > max_y:
                max_y = y
    bbox = None
    if max_x >= 0:
        bbox = [int(min_x), int(min_y), int(max_x + 1), int(max_y + 1)]
    return {
        "none_pixels": int(counts[0]),
        "opaque_pixels": int(counts[1]),
        "translucent_pixels": int(counts[2]),
        "none_fraction": _r(counts[0] / n),
        "opaque_fraction": _r(counts[1] / n),
        "translucent_fraction": _r(counts[2] / n),
        "ui_pixels_fraction": _r((counts[1] + counts[2]) / n),
        "alpha_channel_spread_gt2_pixels": int(spread_gt2),
        "ui_bbox_xyxy": bbox,
    }


# ---------------------------------------------------------------------------
# p18 states-order JSON hash audit
# ---------------------------------------------------------------------------

_STATES_RE = re.compile(r'"states": \{(.*?)\},\n', re.S)


def reorder_states_json(
    raw: bytes, target_order: Optional[Sequence[str]] = None
) -> Optional[bytes]:
    """Return raw JSON bytes with only the top-level ``states`` keys reordered.

    Preserves the demo's exact formatting for every other byte.  Returns None
    when the JSON does not have the expected flat ``states`` object or its key
    set differs from ``target_order``.
    """
    order = list(target_order) if target_order is not None else list(MSVC_STATE_KEY_ORDER)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    m = _STATES_RE.search(text)
    if not m:
        return None
    items = [it.strip() for it in m.group(1).split(", ")]
    by_key: Dict[str, str] = {}
    for it in items:
        if ":" not in it:
            return None
        key = it.split(":", 1)[0].strip()
        if not (key.startswith('"') and key.endswith('"')):
            return None
        key = key[1:-1]
        by_key[key] = it
    if set(by_key.keys()) != set(order) or len(by_key) != len(order):
        return None
    new_block = '"states": {' + ", ".join(by_key[k] for k in order) + "},\n"
    return text.replace(m.group(0), new_block, 1).encode("utf-8")


def audit_p18_json_sha256(
    host_dir: Path, evidence: Dict[str, Any], evidence_rel_path: str = "analysis/ui/runtime/p18_capture_evidence.json"
) -> Dict[str, Any]:
    """Audit committed p18 evidence hashes against a fresh capture directory."""
    host_dir = Path(host_dir)

    def audit_group(kind: str, entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        recs: List[Dict[str, Any]] = []
        png_match = 0
        png_checked = 0
        raw_match = 0
        reorder_match = 0
        unexplained = 0
        missing = 0
        for entry in entries:
            sid = str(entry.get("id") or entry.get("scenario") or "")
            jpath = host_dir / (sid + ".json")
            ppath = host_dir / (sid + ".png")
            committed_json = entry.get("json_sha256")
            committed_png = entry.get("png_sha256")
            committed_png_bytes = entry.get("png_bytes")
            rec: Dict[str, Any] = {
                "id": sid,
                "committed_json_sha256": committed_json,
            }
            if ppath.is_file():
                png_checked += 1
                raw_png = ppath.read_bytes()
                png_ok = (
                    sha256_bytes(raw_png) == committed_png
                    and (committed_png_bytes is None or len(raw_png) == committed_png_bytes)
                )
                if png_ok:
                    png_match += 1
                rec["png_sha256_and_bytes_match"] = bool(png_ok)
            else:
                rec["png_sha256_and_bytes_match"] = None
            if not jpath.is_file():
                missing += 1
                rec["status"] = "missing_json"
                recs.append(rec)
                continue
            raw = jpath.read_bytes()
            observed = sha256_bytes(raw)
            rec["observed_json_sha256"] = observed
            if observed == committed_json:
                raw_match += 1
                rec["status"] = "raw_match"
                rec["states_reordered_json_sha256"] = observed
            else:
                reordered = reorder_states_json(raw, MSVC_STATE_KEY_ORDER)
                reordered_sha = sha256_bytes(reordered) if reordered is not None else None
                rec["states_reordered_json_sha256"] = reordered_sha
                if reordered_sha == committed_json:
                    reorder_match += 1
                    rec["status"] = "states_order_only_diff"
                else:
                    unexplained += 1
                    rec["status"] = "unexplained_mismatch"
            recs.append(rec)
        total = len(entries)
        if total > 0 and raw_match == total:
            status = "raw_match"
        elif total > 0 and missing == 0 and reorder_match == total:
            status = "states_key_order_only_diff"
        elif total > 0 and missing == 0 and (raw_match + reorder_match) == total:
            status = "mixed_raw_and_states_order_diff"
        else:
            status = "mismatch_or_incomplete"
        return {
            "total": total,
            "status": status,
            "png_sha256_and_bytes_checked": png_checked,
            "png_sha256_and_bytes_match": png_match,
            "json_sha256_raw_match": raw_match,
            "json_sha256_states_reorder_match": reorder_match,
            "json_sha256_unexplained_mismatch": unexplained,
            "json_missing": missing,
            "entries": recs,
        }

    gold = audit_group("golden_frames", evidence.get("golden_frames", []))
    seqs = audit_group("flow_sequences", evidence.get("flow_sequences", []))
    examples: Dict[str, Any] = {}
    for grp_name, grp in (("golden_frames", gold), ("flow_sequences", seqs)):
        for rec in grp["entries"]:
            if rec["id"] in ("boot", "title_default", "seq_title_settings_back"):
                examples[rec["id"]] = {
                    "group": grp_name,
                    "committed_json_sha256": rec.get("committed_json_sha256"),
                    "gcc_observed_json_sha256": rec.get("observed_json_sha256"),
                    "states_msvc_order_reordered_json_sha256": rec.get("states_reordered_json_sha256"),
                    "status": rec.get("status"),
                }
    total_all = gold["total"] + seqs["total"]
    raw_all = gold["json_sha256_raw_match"] + seqs["json_sha256_raw_match"]
    reorder_all = (
        gold["json_sha256_states_reorder_match"]
        + seqs["json_sha256_states_reorder_match"]
    )
    unexplained_all = (
        gold["json_sha256_unexplained_mismatch"]
        + seqs["json_sha256_unexplained_mismatch"]
    )
    missing_all = gold["json_missing"] + seqs["json_missing"]
    if total_all and raw_all == total_all:
        conclusion = "all_committed_json_hashes_reproduce_raw"
    elif total_all and missing_all == 0 and reorder_all == total_all and raw_all == 0 and unexplained_all == 0:
        conclusion = "states_key_order_only_cross_compiler_difference"
    else:
        conclusion = "mixed_or_unexplained"
    return {
        "committed_evidence_file": evidence_rel_path,
        "committed_evidence_sha256": None,  # filled by caller when file is known
        "audit_conclusion": conclusion,
        "golden_frames": gold,
        "flow_sequences": seqs,
        "totals": {
            "captures": total_all,
            "png_sha256_and_bytes_match": gold["png_sha256_and_bytes_match"]
            + seqs["png_sha256_and_bytes_match"],
            "json_sha256_raw_match": raw_all,
            "json_sha256_states_reorder_match": reorder_all,
            "json_sha256_unexplained_mismatch": unexplained_all,
            "json_missing": missing_all,
        },
        "msvc_states_key_order": list(MSVC_STATE_KEY_ORDER),
        "root_cause": (
            "src/ui/demo/real_flow_demo.cpp:605-613 serializes flow.states() by "
            "iterating UiFlowRuntime::states(), a std::unordered_map<std::string, "
            "StateValue> (src/ui/flow/ui_flow_runtime.h:143,243). MSVC STL "
            "(cl 19.44.35230, used when the committed evidence was generated) and "
            "GCC libstdc++ 14.2 (current owner/helper build) iterate the 16 keys in "
            "different order. Only the states object key order differs in raw JSON; "
            "re-ordering those keys reproduces every committed json_sha256, and all "
            "PNG sha256/bytes and semantic summary fields match."
        ),
        "recommended_fix": (
            "In src/ui/demo/real_flow_demo.cpp emit states in deterministic sorted "
            "key order (e.g. copy flow.states() into a std::map<std::string, "
            "StateValue> or sort a vector of pairs before printing), then rerun "
            "tools/ui/p18_capture_evidence.py run/analyze to regenerate "
            "analysis/ui/runtime/p18_capture_evidence.json and update any doc hash "
            "references. PNG sha256 values should remain unchanged. Alternatively "
            "hash a canonical JSON serialization in p18_capture_evidence.py, but "
            "evidence must still be regenerated because committed hashes are raw "
            "bytes from the MSVC ordering."
        ),
        "examples": examples,
    }


# ---------------------------------------------------------------------------
# imgdiff (existing p52 comparator) summary
# ---------------------------------------------------------------------------

IMGDIFF_METRIC_KEYS = [
    "ssim_luma",
    "ssim_luma_p05",
    "mae_rgb",
    "psnr_db",
    "changed_pixel_fraction",
    "max_abs_diff",
    "edge_ref_mean",
    "edge_cand_mean",
    "edge_ratio",
    "failing_tiles",
    "hard_fail_tiles",
    "failing_tile_fraction",
    "tile_reason_counts",
]


def imgdiff_default_summary(ref_path: Path, host_path: Path) -> Optional[Dict[str, Any]]:
    try:
        import imgdiff  # local import; tools/parity is on sys.path
    except Exception as exc:  # pragma: no cover - defensive
        return {"error": "imgdiff import failed: %s" % exc}
    try:
        cfg = imgdiff.load_config("default")
        report = imgdiff.compare_files(
            str(ref_path), str(host_path), cfg, write_heatmap=False
        )
    except Exception as exc:
        return {"error": "imgdiff compare failed: %s" % exc}
    metrics = report.get("metrics", {})
    picked = {k: metrics.get(k) for k in IMGDIFF_METRIC_KEYS if k in metrics}
    return {
        "profile": report.get("profile", "default"),
        "verdict": report.get("verdict"),
        "failure_reasons": report.get("failure_reasons", []),
        "normalization": {
            "canvas_width": report.get("normalization", {}).get("canvas_width"),
            "canvas_height": report.get("normalization", {}).get("canvas_height"),
            "analysis_width": report.get("normalization", {}).get("analysis_width"),
            "analysis_height": report.get("normalization", {}).get("analysis_height"),
            "analysis_prefilter": report.get("normalization", {}).get("analysis_prefilter"),
            "aspect_mismatch": report.get("normalization", {}).get("aspect_mismatch"),
        },
        "metrics": picked,
    }


# ---------------------------------------------------------------------------
# Classification / pair assembly
# ---------------------------------------------------------------------------

def classify_pair(mapping: str) -> Tuple[str, List[str]]:
    tags: List[str] = [
        "host_frame_is_real_asset_ui_layer_on_flat_clear_matte",
        "reference_frame_is_full_game_composite_with_scene_or_video_content",
        "pixel_identity_not_expected_or_claimed",
    ]
    if mapping == "mismatch":
        tags.append("documented_reference_pairing_mismatch")
        return "reference_pairing_mismatch", sorted(tags)
    if mapping == "aligned_partial":
        tags.append("host_widget_stack_covers_only_partial_ui_component")
        return "partial_ui_component_only", sorted(tags)
    tags.append("same_screen_ui_widget_stack_scope")
    return "same_screen_ui_layer_only", sorted(tags)


def _safe_rel(path: Path, repo: Path) -> str:
    try:
        return path.resolve().relative_to(repo.resolve()).as_posix()
    except Exception:
        return path.name


def build_report(
    repo: Path,
    shots_dir: Path,
    host_dir: Path,
    evidence_path: Path,
    golden_manifest_path: Path,
    include_imgdiff: bool = True,
) -> Dict[str, Any]:
    repo = repo.resolve()
    shots_dir = shots_dir.resolve()
    host_dir = host_dir.resolve()
    evidence = read_json(evidence_path)
    golden_manifest = read_json(golden_manifest_path)
    evidence_sha = sha256_file(evidence_path)
    manifest_sha = sha256_file(golden_manifest_path)

    curated: Dict[str, Dict[str, Any]] = {}
    for shot in golden_manifest.get("curated_screenshots", []):
        name = str(shot.get("file", "")).split("/")[-1]
        if name:
            curated[name] = shot

    evidence_pairs = {p["id"]: p for p in evidence.get("pairs", [])}
    evidence_golden = {g["id"]: g for g in evidence.get("golden_frames", [])}

    all_shot_files = sorted(p.name for p in shots_dir.glob("*.png"))
    shot_hashes = {name: sha256_file(shots_dir / name) for name in all_shot_files}
    host_files_manifest: Dict[str, Dict[str, Any]] = {}
    pair_entries: List[Dict[str, Any]] = []
    mapping_counts: Dict[str, int] = {}
    classification_counts: Dict[str, int] = {}
    host_ev_default_match = 0
    host_ev_black_match = 0
    host_ev_white_match = 0
    raw_json_match = 0
    reorder_json_match = 0

    mae_values: List[float] = []
    psnr_values: List[float] = []
    ssim_values: List[float] = []
    changed_values: List[float] = []
    host_none_fractions: List[float] = []
    host_ui_fractions: List[float] = []

    for pdef in PAIR_DEFS:
        pid = pdef["id"]
        scenario = pdef["scenario"]
        ref_name = pdef["reference"]
        ref_path = shots_dir / ref_name
        if not ref_path.is_file():
            raise SystemExit("missing original p02 shot: %s" % ref_path)
        default_path = host_dir / (scenario + ".png")
        black_path = host_dir / (scenario + "_black.png")
        white_path = host_dir / (scenario + "_white.png")
        json_path = host_dir / (scenario + ".json")
        if not default_path.is_file():
            raise SystemExit(
                "missing host capture %s in %s (run tools/ui/p18_capture_evidence.py "
                "capture_all/run first)" % (default_path.name, host_dir)
            )
        rw, rh, ref_rgb, ref_meta = dgimage.decode_image(str(ref_path))
        hw, hh, host_rgb, host_meta = dgimage.decode_image(str(default_path))
        ev_pair = evidence_pairs.get(pid)
        if ev_pair is None:
            raise SystemExit("pair %s not present in committed p18 evidence" % pid)
        mapping = str(ev_pair.get("mapping", ""))
        if mapping != pdef["expected_mapping"]:
            raise SystemExit(
                "p18 evidence mapping for %s changed: %r vs expected %r"
                % (pid, mapping, pdef["expected_mapping"])
            )
        mapping_counts[mapping] = mapping_counts.get(mapping, 0) + 1
        classification, gap_tags = classify_pair(mapping)
        classification_counts[classification] = classification_counts.get(classification, 0) + 1

        # Original reference info
        ref_sha = sha256_bytes(ref_path.read_bytes())
        curated_meta = curated.get(ref_name, {})
        original = {
            "file": _safe_rel(ref_path, repo),
            "sha256": ref_sha,
            "bytes": ref_path.stat().st_size,
            "width": rw,
            "height": rh,
            "png_color_type": ref_meta.get("source_color_type"),
            "png_channels": ref_meta.get("source_channels"),
            "curated_description": curated_meta.get("description"),
            "curated_segment": curated_meta.get("segment"),
            "golden_manifest_sha256_match": (
                curated_meta.get("sha256") == ref_sha
                if curated_meta.get("sha256") is not None
                else None
            ),
        }

        # Host capture info
        host_sha = sha256_bytes(default_path.read_bytes())
        host_bytes = default_path.stat().st_size
        black_sha = _sha_if_file(black_path)
        white_sha = _sha_if_file(white_path)
        host_json_raw = json_path.read_bytes() if json_path.is_file() else None
        host_json_sha = sha256_bytes(host_json_raw) if host_json_raw is not None else None
        host_json = json.loads(host_json_raw.decode("utf-8")) if host_json_raw is not None else {}
        ev_candidate = ev_pair.get("candidate_info", {})
        ev_golden = evidence_golden.get(scenario, {})
        ev_json_sha = ev_golden.get("json_sha256")
        reordered_sha = None
        if host_json_raw is not None:
            reordered = reorder_states_json(host_json_raw, MSVC_STATE_KEY_ORDER)
            if reordered is not None:
                reordered_sha = sha256_bytes(reordered)
        raw_match = bool(host_json_sha is not None and host_json_sha == ev_json_sha)
        reorder_match = bool(reordered_sha is not None and reordered_sha == ev_json_sha)
        if raw_match:
            raw_json_match += 1
        if reorder_match:
            reorder_json_match += 1
        default_ev_match = bool(host_sha == ev_candidate.get("png_sha256"))
        black_ev_match = bool(
            black_sha is not None and black_sha == ev_candidate.get("black_png_sha256")
        )
        white_ev_match = bool(
            white_sha is not None and white_sha == ev_candidate.get("white_png_sha256")
        )
        if default_ev_match:
            host_ev_default_match += 1
        if black_ev_match:
            host_ev_black_match += 1
        if white_ev_match:
            host_ev_white_match += 1

        for fname, fpath in (
            (scenario + ".png", default_path),
            (scenario + "_black.png", black_path),
            (scenario + "_white.png", white_path),
            (scenario + ".json", json_path),
        ):
            if fpath.is_file() and fname not in host_files_manifest:
                host_files_manifest[fname] = {
                    "sha256": sha256_file(fpath),
                    "bytes": fpath.stat().st_size,
                }

        host = {
            "scenario": scenario,
            "capture_files": {
                "default": scenario + ".png",
                "black_clear": scenario + "_black.png" if black_sha else None,
                "white_clear": scenario + "_white.png" if white_sha else None,
                "json": scenario + ".json" if host_json_raw is not None else None,
            },
            "sha256": host_sha,
            "bytes": host_bytes,
            "width": hw,
            "height": hh,
            "png_color_type": host_meta.get("source_color_type"),
            "png_channels": host_meta.get("source_channels"),
            "black_clear_sha256": black_sha,
            "white_clear_sha256": white_sha,
            "png_sha256_matches_p18_evidence": default_ev_match,
            "black_sha256_matches_p18_evidence": black_ev_match,
            "white_sha256_matches_p18_evidence": white_ev_match,
            "stack_screens": host_json.get("stack_screens", ev_candidate.get("stack_screens", [])),
            "stack_assets": host_json.get("stack_assets", []),
            "focus_path": host_json.get("focus_path", ""),
            "backend": host_json.get("backend", "quad"),
            "viewport": host_json.get("viewport", [hw, hh]),
            "fnv1a64": host_json.get("fnv1a64", ev_candidate.get("fnv1a64")),
            "stats": host_json.get("stats", ev_candidate.get("stats", {})),
            "json_sha256": {
                "observed": host_json_sha,
                "committed_evidence": ev_json_sha,
                "matches_committed_raw": raw_match,
                "states_reordered_sha256": reordered_sha,
                "matches_committed_after_states_reorder": reorder_match,
            },
        }

        dims_equal = (rw, rh) == (hw, hh)
        bytes_equal = default_path.stat().st_size == ref_path.stat().st_size
        sha_equal = host_sha == ref_sha

        if dims_equal:
            native = native_pixel_metrics(ref_rgb, host_rgb)
        else:
            native = {"error": "dimension_mismatch", "reference": [rw, rh], "host": [hw, hh]}

        matte: Optional[Dict[str, Any]] = None
        if black_sha and white_sha:
            bw, bh, black_rgb, _ = dgimage.decode_image(str(black_path))
            ww, wh, white_rgb, _ = dgimage.decode_image(str(white_path))
            if (bw, bh) == (hw, hh) and (ww, wh) == (hw, hh):
                matte = matte_from_clears(black_rgb, white_rgb, hw, hh)
                matte.update({
                    "derived_from": [black_path.name, white_path.name],
                    "clear_color_hex": CLEAR_DEFAULT_HEX,
                })

        imgdiff_summary = (
            imgdiff_default_summary(ref_path, default_path) if include_imgdiff else None
        )

        if native.get("mae_rgb") is not None:
            mae_values.append(native["mae_rgb"])
        if native.get("psnr_db") is not None:
            psnr_values.append(native["psnr_db"])
        if imgdiff_summary and imgdiff_summary.get("metrics", {}).get("ssim_luma") is not None:
            ssim_values.append(imgdiff_summary["metrics"]["ssim_luma"])
        if native.get("changed_pixel_fraction_gt4") is not None:
            changed_values.append(native["changed_pixel_fraction_gt4"])
        if matte is not None:
            host_none_fractions.append(matte["none_fraction"])
            host_ui_fractions.append(matte["ui_pixels_fraction"])

        gaps = [
            "host_capture_is_ui_widget_stack_only_over_flat_clear_matte",
            "reference_is_full_game_frame_with_video_or_3d_scene_content_absent_from_host",
            "pixel_identity_not_expected_and_not_claimed_for_this_pair",
        ]
        if mapping == "mismatch":
            gaps.append("documented_pairing_mismatch_reference_is_not_the_same_screen_state")
        elif mapping == "aligned_partial":
            gaps.append("host_stack_renders_only_part_of_reference_ui_component_set")
        else:
            gaps.append("background_scene_or_video_backdrop_not_rendered_in_host_capture")
        gaps.sort()

        pair_entries.append({
            "id": pid,
            "scenario": scenario,
            "classification": classification,
            "p18_mapping": mapping,
            "p18_mapping_note": ev_pair.get("mapping_note"),
            "pixel_identical_expected": False,
            "assessment": pdef["assessment"],
            "gap_tags": gap_tags,
            "gaps": gaps,
            "original": original,
            "host": host,
            "byte_and_dimension": {
                "dimensions_identical": bool(dims_equal),
                "bytes_identical": bool(bytes_equal),
                "sha256_identical": bool(sha_equal),
                "original_bytes": ref_path.stat().st_size,
                "host_bytes": host_bytes,
                "original_sha256": ref_sha,
                "host_sha256": host_sha,
            },
            "ui_layer_matte_from_white_black_clears": matte,
            "metrics_native_960x540": native,
            "metrics_imgdiff_default_profile": imgdiff_summary,
        })

    mapped_scenarios = {p["scenario"] for p in pair_entries}
    mapped_refs = {p["original"]["file"].split("/")[-1] for p in pair_entries}
    evidence_ids = [str(g.get("id")) for g in evidence.get("golden_frames", [])]
    unmapped_host = sorted(sid for sid in evidence_ids if sid not in mapped_scenarios)
    unmapped_shots = sorted(name for name in all_shot_files if name not in mapped_refs)

    audit = audit_p18_json_sha256(
        host_dir, evidence, evidence_rel_path=_safe_rel(evidence_path, repo)
    )
    audit["committed_evidence_sha256"] = evidence_sha
    audit["committed_evidence_bytes"] = evidence_path.stat().st_size

    def metric_range(values: List[float]) -> Optional[Dict[str, float]]:
        if not values:
            return None
        return {"min": _r(min(values)), "max": _r(max(values))}

    summary = {
        "pairs_total": len(pair_entries),
        "unique_original_shots_referenced": len(mapped_refs),
        "unique_host_scenarios_referenced": len(mapped_scenarios),
        "classification_counts": dict(sorted(classification_counts.items())),
        "p18_mapping_counts": dict(sorted(mapping_counts.items())),
        "pixel_identical_pairs": sum(
            1 for p in pair_entries if p["byte_and_dimension"]["sha256_identical"]
        ),
        "byte_identical_pairs": sum(
            1 for p in pair_entries if p["byte_and_dimension"]["bytes_identical"]
        ),
        "dimension_matching_pairs": sum(
            1 for p in pair_entries if p["byte_and_dimension"]["dimensions_identical"]
        ),
        "all_pairs_are_960x540": all(
            p["byte_and_dimension"]["dimensions_identical"]
            and p["original"]["width"] == FRAME_W
            and p["original"]["height"] == FRAME_H
            for p in pair_entries
        ),
        "host_png_evidence_matches": {
            "default": host_ev_default_match,
            "black_clear": host_ev_black_match,
            "white_clear": host_ev_white_match,
            "total_pairs": len(pair_entries),
        },
        "host_json_sha256_matches": {
            "raw_bytes": raw_json_match,
            "after_msvc_states_order_reorder": reorder_json_match,
            "total_pairs": len(pair_entries),
        },
        "metrics_native_960x540_ranges": {
            "mae_rgb": metric_range(mae_values),
            "psnr_db": metric_range(psnr_values),
            "changed_pixel_fraction_gt4": metric_range(changed_values),
        },
        "metrics_imgdiff_default_profile_ranges": {
            "ssim_luma": metric_range(ssim_values),
        },
        "host_ui_matte_ranges": {
            "none_fraction": metric_range(host_none_fractions),
            "ui_pixels_fraction": metric_range(host_ui_fractions),
        },
        "honest_status": (
            "0/%d pairs are pixel-identical and no full-frame pixel parity is "
            "claimed. Original p02 shots are full 960x540 game frames; p18 host "
            "captures are real-asset UI widget stacks composited over a flat "
            "%s clear matte and omit video/3D scene backdrops. 2/15 pairs are "
            "documented reference-pairing mismatches, 4/15 are partial UI "
            "components, 9/15 show the same UI screen scope. These comparisons "
            "are UI-layer evidence only; full-frame parity requires a host "
            "capture that composites the real scene/video/HUD, and correct "
            "reference frames for the two mismatch pairs."
            % (len(pair_entries), CLEAR_DEFAULT_HEX)
        ),
    }

    inputs = {
        "p02_golden_manifest": {
            "file": _safe_rel(golden_manifest_path, repo),
            "sha256": manifest_sha,
            "bytes": golden_manifest_path.stat().st_size,
        },
        "p18_capture_evidence": {
            "file": _safe_rel(evidence_path, repo),
            "sha256": evidence_sha,
            "bytes": evidence_path.stat().st_size,
        },
        "p02_shot_sha256": {name: shot_hashes[name] for name in all_shot_files},
        "host_capture_files": {
            name: host_files_manifest[name] for name in sorted(host_files_manifest)
        },
    }

    coverage = {
        "original_curated_shots_total": len(all_shot_files),
        "original_curated_shots_referenced": sorted(mapped_refs),
        "original_curated_shots_unmapped": unmapped_shots,
        "host_capture_scenarios_total": len(evidence_ids),
        "host_capture_scenarios_paired": sorted(mapped_scenarios),
        "host_capture_scenarios_unmapped": unmapped_host,
        "mapping_note": (
            "Only the 15 pairs curated by p18 are compared here; the remaining "
            "original shots and host scenarios have no one-to-one screen mapping "
            "and are listed explicitly rather than force-paired."
        ),
        "scope_notes": [
            "p18 host captures use dg_ui_real_flow_demo backend=quad at 960x540 "
            "with default clear %s and black/white clear variants for matte "
            "classification." % CLEAR_DEFAULT_HEX,
            "host frames render recovered UI widget stacks only; 3D scene, "
            "characters, video/mascot backdrops, live dialogue and full HUD "
            "composites seen in p02 originals are absent by construction.",
            "Two p02 probes are documented p18 pairing mismatches (search_mode, "
            "game_over); they compare different screen states and must not be "
            "treated as visual parity evidence.",
            "Full-frame imgdiff verdicts are all FAIL (and are expected to be) "
            "because the candidate intentionally omits the scene backdrop; see "
            "per-pair metrics for measured values.",
        ],
    }

    report = {
        "schema": SCHEMA,
        "generator": {
            "name": TOOL_NAME,
            "version": TOOL_VERSION,
            "deterministic": True,
            "notes": "No timestamps or machine-specific absolute paths are recorded.",
        },
        "comparison_contract": {
            "original": (
                "p02 curated 960x540 full-game frame captured from the shipping "
                "UE 5.8 build (analysis/rev/captures/shots)"
            ),
            "host": (
                "p18 host-v0 real-asset UI flow capture from dg_ui_real_flow_demo "
                "(backend=quad, 960x540, default clear %s, flat clear matte with "
                "no 3D/video background)" % CLEAR_DEFAULT_HEX
            ),
            "pixel_identical_expected": False,
        },
        "reproduction": {
            "command": (
                "python tools/parity/p20_screenshot_pairs.py build --host-dir "
                "<p18_capture_dir> --out analysis/parity/p20_screenshot_pairs.json"
            ),
            "host_capture_origin": (
                "tools/ui/p18_capture_evidence.py capture_all/run writes the 67 "
                "PNG + 67 JSON captures for 28 scenarios (default/black/white, "
                "5 flow sequences, 6 d04 cross-checks); this tool needs the 14 "
                "paired scenarios' PNG/JSON plus all 28+5 JSONs for the hash audit."
            ),
            "host_captures_committed": False,
            "reason_not_committed": (
                "game-asset-derived PNG captures are 139 MB and forbidden in git "
                "by the artifact budget/original-assets rules; only hashes and "
                "derived JSON metrics are committed."
            ),
        },
        "summary": summary,
        "coverage": coverage,
        "p18_evidence_json_sha256_audit": audit,
        "inputs": inputs,
        "pairs": pair_entries,
    }
    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="compare p02 shots with p18 host captures")
    b.add_argument("--repo", type=Path, default=REPO_ROOT)
    b.add_argument("--host-dir", type=Path, required=True,
                   help="p18 capture directory (PNG+JSON from dg_ui_real_flow_demo)")
    b.add_argument("--shots-dir", type=Path, default=None)
    b.add_argument("--evidence", type=Path, default=None)
    b.add_argument("--golden-manifest", type=Path, default=None)
    b.add_argument("--out", type=Path, default=None)
    b.add_argument("--skip-imgdiff", action="store_true",
                   help="omit imgdiff default-profile metrics (faster, not used "
                        "for the committed manifest)")
    b.add_argument("--print-json", action="store_true")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command != "build":
        return 2
    repo = args.repo.resolve()
    shots_dir = (args.shots_dir or repo / "analysis/rev/captures/shots").resolve()
    host_dir = args.host_dir.resolve()
    evidence_path = (
        args.evidence or repo / "analysis/ui/runtime/p18_capture_evidence.json"
    ).resolve()
    golden_manifest_path = (
        args.golden_manifest or repo / "analysis/rev/captures/golden_manifest.json"
    ).resolve()
    out_path = (
        args.out or repo / "analysis/parity/p20_screenshot_pairs.json"
    ).resolve()

    report = build_report(
        repo=repo,
        shots_dir=shots_dir,
        host_dir=host_dir,
        evidence_path=evidence_path,
        golden_manifest_path=golden_manifest_path,
        include_imgdiff=not args.skip_imgdiff,
    )
    data = write_json(out_path, report)
    print("host_dir:", host_dir)
    print("out:", out_path, len(data), "bytes", sha256_bytes(data))
    print("pairs:", report["summary"]["pairs_total"],
          "classifications:", json.dumps(report["summary"]["classification_counts"], sort_keys=True))
    print("p18 audit:", report["p18_evidence_json_sha256_audit"]["audit_conclusion"],
          json.dumps(report["p18_evidence_json_sha256_audit"]["totals"], sort_keys=True))
    if args.print_json:
        print(data.decode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
