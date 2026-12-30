#!/usr/bin/env python3
"""Independent verification of the p88 host-UI / original-screenshot parity evidence (agent-46 helper).

This tool is intentionally independent from the p88 owner/harness code paths:
it reads a *fresh* set of host frames rendered on a separate build/VM from the
committed p88 tree, recomputes the frame hashes and matte linearity statistics
directly from those PNGs, checks the exact authoured colour pixels against the
committed original captures, and diffs the fresh parity evidence against the
committed owner evidence entry by entry.

It never writes into the repository asset cache and never trusts a frame/sidecar
hash without recomputing it.

Usage (paths outside the repo are cache/work paths):
  python tools/ui/p88_agent46_verify.py \
    --repo . \
    --frames-dir C:/dgps4-cache/a46/p88/frames \
    --independent-evidence C:/dgps4-cache/a46/p88/p88_parity.json \
    --owner-evidence analysis/ui/runtime/p88_parity.json \
    --owner-frames C:/dgps4-cache/a46/p88/owner_frames_snapshot \
    --out analysis/ui/runtime/p88_agent46_verify.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "parity"))
import dgimage  # noqa: E402


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fnv1a64_rgba_opaque(rgb: bytes) -> int:
    """FNV-1a 64 over RGBA-opaque (A=255) pixels; matches dg.ui-flow-capture sidecars."""
    h = 0xCBF29CE484222325
    prime = 0x100000001B3
    mask = 0xFFFFFFFFFFFFFFFF
    # process rgb with alpha 255 interleaved, four bytes at a time
    for i in range(0, len(rgb), 3):
        h = ((h ^ rgb[i]) * prime) & mask
        h = ((h ^ rgb[i + 1]) * prime) & mask
        h = ((h ^ rgb[i + 2]) * prime) & mask
        h = ((h ^ 255) * prime) & mask
    return h


def fnv1a64_bytes(data: bytes) -> int:
    h = 0xCBF29CE484222325
    prime = 0x100000001B3
    mask = 0xFFFFFFFFFFFFFFFF
    for b in data:
        h = ((h ^ b) * prime) & mask
    return h


def decode_frame(path: Path) -> Tuple[int, int, bytes]:
    w, h, rgb, _meta = dgimage.decode_image(str(path))
    return w, h, rgb


def matte_spread(black: bytes, white: bytes) -> Tuple[int, List[Dict[str, Any]]]:
    """Return (pixels with per-channel white-black delta spread > 2, outlier details)."""
    n = len(black) // 3
    count = 0
    outliers: List[Dict[str, Any]] = []
    for i in range(n):
        i3 = 3 * i
        dr = white[i3] - black[i3]
        dg = white[i3 + 1] - black[i3 + 1]
        db = white[i3 + 2] - black[i3 + 2]
        spread = max(dr, dg, db) - min(dr, dg, db)
        if spread > 2:
            count += 1
            if len(outliers) < 24:
                outliers.append({"x": i % 960, "y": i // 960, "deltas": [dr, dg, db], "spread": spread})
    return count, outliers


def count_exact(rgb: bytes, color: Tuple[int, int, int]) -> Tuple[int, Optional[List[int]]]:
    r, g, b = color
    count = 0
    minx = miny = 10 ** 9
    maxx = maxy = -1
    for i in range(0, len(rgb), 3):
        if rgb[i] == r and rgb[i + 1] == g and rgb[i + 2] == b:
            count += 1
            p = i // 3
            x, y = p % 960, p // 960
            if x < minx:
                minx = x
            if x > maxx:
                maxx = x
            if y < miny:
                miny = y
            if y > maxy:
                maxy = y
    bbox = [minx, miny, maxx, maxy] if count else None
    return count, bbox


def label_region_stats(rgb: bytes, x0: int, y0: int, x1: int, y1: int) -> Dict[str, int]:
    """Classify pixels in the Continue-button label region of a 960x540 frame."""
    gray = pink = ff = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            i = (y * 960 + x) * 3
            r, g, b = rgb[i], rgb[i + 1], rgb[i + 2]
            if (r, g, b) == (192, 192, 192):
                gray += 1
            if (r, g, b) == (255, 0, 90):
                ff += 1
            if 130 <= r <= 145 and 15 <= g <= 30 and 58 <= b <= 74:
                pink += 1
    return {"C0C0C0_pixels": gray, "FF005A_pixels": ff, "dimmed_pink_139_22_66_pixels": pink}


def compare_exe_bytes(path_a: Path, path_b: Path) -> Dict[str, Any]:
    a = path_a.read_bytes()
    b = path_b.read_bytes()
    if len(a) != len(b):
        return {"same_size": False, "size_a": len(a), "size_b": len(b)}
    diffs = [i for i in range(len(a)) if a[i] != b[i]]
    ranges: List[List[int]] = []
    for i in diffs:
        if ranges and i - ranges[-1][1] <= 16:
            ranges[-1][1] = i
        else:
            ranges.append([i, i])
    return {
        "same_size": True,
        "size": len(a),
        "sha256_a": sha256_bytes(a),
        "sha256_b": sha256_bytes(b),
        "differing_bytes": len(diffs),
        "differing_ranges": len(ranges),
        "ranges": [[hex(s), hex(e)] for s, e in ranges],
    }


def load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


# Fields in per-scenario port_frames metadata that embed absolute host paths and
# are therefore expected to differ between independent build hosts.
VOLATILE_PORT_KEY_SUFFIXES = ("json_sha256", "sidecar_json_sha256")


def compare_port_frames(owner_pf: Dict[str, Any], fresh: Dict[str, Any]) -> Dict[str, Any]:
    matching = []
    mismatching = []
    for scenario in sorted(owner_pf):
        o = owner_pf[scenario]
        f = fresh.get(scenario)
        if f is None:
            mismatching.append({"scenario": scenario, "field": "<missing>"})
            continue
        for key in sorted(o):
            if key in ("json_sha256", "sidecar_json_sha256"):
                continue
            if key not in f:
                mismatching.append({"scenario": scenario, "field": key, "reason": "missing in fresh"})
            elif f[key] != o[key]:
                mismatching.append({"scenario": scenario, "field": key, "owner": o[key], "fresh": f[key]})
        matching.append(scenario)
    return {
        "scenarios": len(owner_pf),
        "fresh_scenarios": len(fresh),
        "compared_fields": "all port_frames metadata except path-dependent json_sha256/sidecar_json_sha256",
        "matching_scenarios": len(matching),
        "mismatches": mismatching,
    }


def flatten(value: Any, prefix: str = "") -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    if isinstance(value, dict):
        for k, v in value.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(value, list):
        out[prefix] = json.dumps(value, sort_keys=True)
    else:
        out[prefix] = value
    return out


def compare_evidence(owner: Dict[str, Any], indep: Dict[str, Any], tol: float = 1e-6) -> Dict[str, Any]:
    diffs: List[Dict[str, Any]] = []
    # summary (excluding label/exe/evidence-path style fields)
    skip_prefixes = ("port_run.", "port_frames.")
    of = flatten(owner.get("summary", {}), "summary")
    ff = flatten(indep.get("summary", {}), "summary")
    for key in sorted(set(of) | set(ff)):
        if of.get(key) != ff.get(key):
            diffs.append({"scope": "summary", "key": key, "owner": of.get(key), "indep": ff.get(key)})
    # entries
    o_entries = {e["id"]: e for e in owner["entries"]}
    i_entries = {e["id"]: e for e in indep["entries"]}
    entry_diffs: List[Dict[str, Any]] = []
    for eid in sorted(set(o_entries) | set(i_entries)):
        oe = o_entries.get(eid)
        ie = i_entries.get(eid)
        if oe is None or ie is None:
            entry_diffs.append({"id": eid, "reason": "missing entry"})
            continue
        ofl = flatten(oe)
        ifl = flatten(ie)
        for key in sorted(set(ofl) | set(ifl)):
            if key.startswith("pair_files."):
                continue
            # sidecar JSON bytes embed the absolute repo bindings path; the same
            # scenario rendered from another build directory has a different JSON
            # file sha256 while all content hashes in that JSON stay identical.
            if key.endswith("json_sha256"):
                continue
            ov = ofl.get(key)
            iv = ifl.get(key)
            if isinstance(ov, float) and isinstance(iv, float):
                if abs(ov - iv) <= tol:
                    continue
            if ov != iv:
                entry_diffs.append({"id": eid, "key": key, "owner": ov, "indep": iv})
    return {"summary_diffs": diffs, "entry_diffs": entry_diffs, "entry_diff_count": len(entry_diffs)}


def verify(args: argparse.Namespace) -> Dict[str, Any]:
    repo = Path(args.repo).resolve()
    frames_dir = Path(args.frames_dir).resolve()
    owner_evidence = load_json(Path(args.owner_evidence))
    indep_evidence = load_json(Path(args.independent_evidence))

    result: Dict[str, Any] = {
        "schema": "dg.p88.agent46.verify/1",
        "role": "independent helper verification (agent-46)",
        "generator": "tools/ui/p88_agent46_verify.py",
        "checked_tree": args.tree_sha,
        "checks": {},
    }

    # 1. Fresh frames: recompute PNG/sha256/sidecar hashes from the actual PNG files.
    fresh_frames: Dict[str, Any] = {}
    for png in sorted(frames_dir.glob("*.png")):
        if png.stem.endswith("_black") or png.stem.endswith("_white"):
            continue
        scenario = png.stem
        sidecar_path = frames_dir / f"{scenario}.json"
        w, h, rgb = decode_frame(png)
        rgba_fnv = fnv1a64_rgba_opaque(rgb)
        entry = {
            "scenario": scenario,
            "width": w,
            "height": h,
            "png_sha256": sha256_bytes(png.read_bytes()),
            "rgb_sha256": sha256_bytes(rgb),
            "rgb_fnv1a64": f"0x{fnv1a64_bytes(rgb):016X}",
            "rgba_opaque_fnv1a64": f"0x{rgba_fnv:016X}",
        }
        if sidecar_path.exists():
            sc = load_json(sidecar_path)
            entry["sidecar_fnv1a64"] = sc.get("fnv1a64")
            entry["sidecar_fnv_match"] = sc.get("fnv1a64", "").upper() == f"0x{rgba_fnv:016X}"
            entry["stats"] = sc.get("stats", {})
            entry["states"] = sc.get("states", {})
            entry["last_errors"] = sc.get("last_errors", [])
        fresh_frames[scenario] = entry
    result["checks"]["fresh_frames"] = {
        "count": len(fresh_frames),
        "sidecar_fnv_matches": sum(1 for v in fresh_frames.values() if v.get("sidecar_fnv_match")),
        "scenarios": sorted(fresh_frames),
    }

    # 2. Compare fresh per-scenario port metadata with the owner's committed evidence.
    # The owner evidence's port_frames map is keyed by scenario; build fresh metadata
    # from the same p88_parity semantics using our recomputed hashes.
    owner_pf = owner_evidence["port_frames"]
    pf_mismatch: List[Dict[str, Any]] = []
    for scenario in sorted(owner_pf):
        o = owner_pf[scenario]
        f = fresh_frames.get(scenario)
        if f is None:
            pf_mismatch.append({"scenario": scenario, "field": "<missing>"})
            continue
        for key in ("width", "height", "png_sha256", "rgb_sha256", "rgb_fnv1a64", "rgba_opaque_fnv1a64", "sidecar_fnv1a64"):
            if key in o and o[key] != f.get(key):
                pf_mismatch.append({"scenario": scenario, "field": key, "owner": o[key], "fresh": f.get(key)})
        if o.get("fnv1a64") != f.get("sidecar_fnv1a64"):
            pf_mismatch.append({"scenario": scenario, "field": "fnv1a64", "owner": o.get("fnv1a64"), "fresh": f.get("sidecar_fnv1a64")})
        for key, oval in (o.get("stats") or {}).items():
            fval = (f.get("stats") or {}).get(key)
            if oval != fval:
                pf_mismatch.append({"scenario": scenario, "field": f"stats.{key}", "owner": oval, "fresh": fval})
        for key, oval in (o.get("states") or {}).items():
            fval = (f.get("states") or {}).get(key)
            if oval != fval:
                pf_mismatch.append({"scenario": scenario, "field": f"states.{key}", "owner": oval, "fresh": fval})
        # matte inputs black/white PNG + RGB hashes
        for variant, suffix in (("black", "_black"), ("white", "_white")):
            p = frames_dir / f"{scenario}{suffix}.png"
            if not p.exists():
                pf_mismatch.append({"scenario": scenario, "field": f"matte_inputs.{variant}_png", "fresh": "missing"})
                continue
            w, h, rgb = decode_frame(p)
            bw = sha256_bytes(p.read_bytes())
            brgb = sha256_bytes(rgb)
            if o.get("matte_inputs", {}).get(f"{variant}_png_sha256") != bw:
                pf_mismatch.append({"scenario": scenario, "field": f"matte_inputs.{variant}_png_sha256", "owner": o.get("matte_inputs", {}).get(f"{variant}_png_sha256"), "fresh": bw})
            if o.get("matte_inputs", {}).get(f"{variant}_rgb_sha256") != brgb:
                pf_mismatch.append({"scenario": scenario, "field": f"matte_inputs.{variant}_rgb_sha256", "owner": o.get("matte_inputs", {}).get(f"{variant}_rgb_sha256"), "fresh": brgb})
        # static metadata from sidecar
        sc_path = frames_dir / f"{scenario}.json"
        if sc_path.exists():
            sc = load_json(sc_path)
            for key in ("backend", "draw_calls", "live_textures", "library", "texture_paths_used", "unresolved_resources", "video_brush_resources", "material_brush_resources", "sprite_brush_resources", "stack_assets", "stack_screens", "viewport", "language", "description", "focus_path"):
                if key in o and key in sc and o[key] != sc[key]:
                    pf_mismatch.append({"scenario": scenario, "field": key, "owner": o[key], "fresh": sc[key]})
            for key in ("pages_loaded", "pages_requested", "page_failures"):
                if (o.get("fonts") or {}).get(key) != (sc.get("fonts") or {}).get(key):
                    pf_mismatch.append({"scenario": scenario, "field": f"fonts.{key}", "owner": (o.get("fonts") or {}).get(key), "fresh": (sc.get("fonts") or {}).get(key)})
    result["checks"]["port_frames_vs_owner"] = {
        "scenarios_expected": len(owner_pf),
        "scenarios_fresh": len(fresh_frames),
        "mismatch_count": len(pf_mismatch),
        "mismatches": pf_mismatch[:40],
    }

    # 2b. Compare all 84 rendered frame hashes (28 scenarios x 3 clears) with the
    # committed capture-harness report (includes scenarios not referenced by the
    # 66-entry mapping, e.g. settings_basic / settings_confirm / pause etc.).
    harness_mismatch: List[Dict[str, Any]] = []
    harness_path = Path(args.owner_harness_report)
    harness_checked = 0
    if harness_path.exists():
        harness = load_json(harness_path)
        owner_scenarios = {s["scenario"]: s for s in harness.get("render", {}).get("scenarios", [])}
        result["checks"]["originals_manifest"] = {
            "owner_totals": harness.get("originals", {}).get("totals"),
            "owner_ok": harness.get("originals", {}).get("ok"),
            "mapping_sha256": harness.get("mapping", {}).get("sha256"),
        }
        for scenario, o in sorted(owner_scenarios.items()):
            f = fresh_frames.get(scenario)
            if f is None:
                harness_mismatch.append({"scenario": scenario, "field": "<missing>"})
                continue
            harness_checked += 1
            for field, fval in (
                ("default_fnv1a64", f.get("rgba_opaque_fnv1a64")),
                ("draw_calls", (load_json(frames_dir / f"{scenario}.json").get("draw_calls") if (frames_dir / f"{scenario}.json").exists() else None)),
                ("text_missing_glyphs", (f.get("stats") or {}).get("text_missing_glyphs")),
            ):
                if o.get(field) != fval:
                    harness_mismatch.append({"scenario": scenario, "field": field, "owner": o.get(field), "fresh": fval})
            for variant, suffix in (("black", "_black"), ("white", "_white")):
                p = frames_dir / f"{scenario}{suffix}.png"
                if not p.exists():
                    harness_mismatch.append({"scenario": scenario, "field": f"{variant}_fnv1a64", "fresh": "missing"})
                    continue
                _, _, rgb = decode_frame(p)
                fval = f"0x{fnv1a64_rgba_opaque(rgb):016X}"
                if o.get(f"{variant}_fnv1a64") != fval:
                    harness_mismatch.append({"scenario": scenario, "field": f"{variant}_fnv1a64", "owner": o.get(f"{variant}_fnv1a64"), "fresh": fval})
    result["checks"]["all_frames_vs_owner_harness"] = {
        "scenarios_expected": 28,
        "scenarios_checked": harness_checked,
        "frame_hashes_checked": harness_checked * 3,
        "mismatch_count": len(harness_mismatch),
        "mismatches": harness_mismatch[:40],
    }

    # 3. Fresh parity evidence vs owner evidence (entry by entry, numeric tolerance 1e-6).
    ev_cmp = compare_evidence(owner_evidence, indep_evidence)
    result["checks"]["evidence_vs_owner"] = {
        "summary_diff_count": len(ev_cmp["summary_diffs"]),
        "summary_diffs": ev_cmp["summary_diffs"][:20],
        "entry_diff_count": ev_cmp["entry_diff_count"],
        "entry_diffs": ev_cmp["entry_diffs"][:30],
        "entries_compared": len(owner_evidence["entries"]),
    }

    # 4. Independent matte linearity audit over all scenarios (black/white clears).
    matte: Dict[str, Any] = {}
    total_outliers = 0
    for scenario in sorted(fresh_frames):
        bp = frames_dir / f"{scenario}_black.png"
        wp = frames_dir / f"{scenario}_white.png"
        if not (bp.exists() and wp.exists()):
            matte[scenario] = {"error": "missing black/white frame"}
            continue
        _, _, black = decode_frame(bp)
        _, _, white = decode_frame(wp)
        spread, outliers = matte_spread(black, white)
        total_outliers += spread
        matte[scenario] = {"spread_gt2_pixels": spread, "outliers": outliers}
    result["checks"]["matte_linearity"] = {
        "scenarios_checked": len(matte),
        "total_spread_gt2_pixels": total_outliers,
        "per_scenario": matte,
    }

    # 5. Direct colour checks against real original captures.
    color_checks: Dict[str, Any] = {}
    title_save = frames_dir / "title_has_save.png"
    title_def = frames_dir / "title_default.png"
    if title_save.exists() and title_def.exists():
        _, _, rgb_save = decode_frame(title_save)
        _, _, rgb_def = decode_frame(title_def)
        n_save, bbox_save = count_exact(rgb_save, (255, 0, 90))
        n_def, bbox_def = count_exact(rgb_def, (255, 0, 90))
        fill_def, _ = count_exact(rgb_def, (46, 43, 48))
        color_checks["port_title_has_save_exact_FF005A"] = {"pixels": n_save, "bbox_xyxy": bbox_save}
        color_checks["port_title_default_exact_FF005A"] = {"pixels": n_def, "bbox_xyxy": bbox_def}
        color_checks["port_title_default_exact_2E2B30"] = {"pixels": fill_def}
        color_checks["title_default_vs_has_save_distinct"] = (
            fresh_frames.get("title_default", {}).get("png_sha256") != fresh_frames.get("title_has_save", {}).get("png_sha256")
        )

        # Disabled Continue label region (owner documented residual): count the
        # port's opaque C0C0C0 disabled text vs original dimmed-pink pixels.
        color_checks["disabled_continue_label_region_455_349_505_361"] = {
            "port_title_default": label_region_stats(rgb_def, 455, 349, 505, 361),
            "port_title_has_save": label_region_stats(rgb_save, 455, 349, 505, 361),
        }
    orig_save = repo / "analysis/rev/captures/shots/139_title_after_save_b.png"
    orig_def = repo / "analysis/rev/captures/shots/006_video_05.png"
    for label, path in (("original_139_title_after_save_b", orig_save), ("original_006_video_05", orig_def)):
        if path.exists():
            _, _, rgb = decode_frame(path)
            n_pink, bbox_pink = count_exact(rgb, (255, 0, 90))
            n_fill, _ = count_exact(rgb, (45, 43, 46))
            color_checks[label] = {
                "exact_FF005A_pixels": n_pink,
                "FF005A_bbox_xyxy": bbox_pink,
                "exact_2D2B2E_pixels": n_fill,
                "continue_label_region_455_349_505_361": label_region_stats(rgb, 455, 349, 505, 361),
            }
    result["checks"]["colour_checks"] = color_checks

    # 6. Sidecar health summary: placeholders/unresolved/missing glyph counters.
    placeholders = 0
    unresolved = 0
    upload_failures = 0
    missing_glyph_scenarios = []
    for scenario, f in sorted(fresh_frames.items()):
        stats = f.get("stats") or {}
        placeholders += int(stats.get("placeholders", 0) or 0)
        unresolved += int(stats.get("unresolved", 0) or 0)
        upload_failures += int(stats.get("upload_failures", 0) or 0)
        mg = int(stats.get("text_missing_glyphs", 0) or 0)
        rg = int(stats.get("text_replacement_glyphs", 0) or 0)
        if mg or rg:
            missing_glyph_scenarios.append({"scenario": scenario, "text_missing_glyphs": mg, "text_replacement_glyphs": rg})
    result["checks"]["sidecar_health"] = {
        "placeholders_total": placeholders,
        "unresolved_total": unresolved,
        "upload_failures_total": upload_failures,
        "missing_glyph_scenarios": missing_glyph_scenarios,
        "scenarios_with_last_errors": sorted(s for s, f in fresh_frames.items() if f.get("last_errors")),
    }

    # 7. Optional binary comparison (rebuilt exe vs owner exe) to explain sha differences.
    if args.exe_a and args.exe_b:
        result["checks"]["exe_binary_diff"] = compare_exe_bytes(Path(args.exe_a), Path(args.exe_b))

    ok = (
        result["checks"]["port_frames_vs_owner"]["mismatch_count"] == 0
        and result["checks"]["all_frames_vs_owner_harness"]["mismatch_count"] == 0
        and result["checks"]["evidence_vs_owner"]["summary_diff_count"] == 0
        and result["checks"]["evidence_vs_owner"]["entry_diff_count"] == 0
        and result["checks"]["sidecar_health"]["placeholders_total"] == 0
        and result["checks"]["sidecar_health"]["unresolved_total"] == 0
        and result["checks"]["sidecar_health"]["upload_failures_total"] == 0
    )
    result["ok"] = ok
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=str(REPO_ROOT))
    ap.add_argument("--frames-dir", required=True)
    ap.add_argument("--independent-evidence", required=True)
    ap.add_argument("--owner-evidence", default=None)
    ap.add_argument("--owner-harness-report", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--tree-sha", default="")
    ap.add_argument("--exe-a", default="")
    ap.add_argument("--exe-b", default="")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    if not args.owner_evidence:
        args.owner_evidence = str(repo / "analysis/ui/runtime/p88_parity.json")
    if not args.owner_harness_report:
        args.owner_harness_report = str(repo / "analysis/ui/runtime/p88_capture_harness.json")
    res = verify(args)
    text = json.dumps(res, indent=2, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)
    c = res["checks"]
    print(
        "p88 agent46 verify: frames=%d harness_scenarios=%d port_frame_mismatches=%d harness_mismatches=%d "
        "summary_diffs=%d entry_diffs=%d matte_outliers=%d missing_glyph_scenarios=%d ok=%s"
        % (
            c["fresh_frames"]["count"],
            c["all_frames_vs_owner_harness"]["scenarios_checked"],
            c["port_frames_vs_owner"]["mismatch_count"],
            c["all_frames_vs_owner_harness"]["mismatch_count"],
            c["evidence_vs_owner"]["summary_diff_count"],
            c["evidence_vs_owner"]["entry_diff_count"],
            c["matte_linearity"]["total_spread_gt2_pixels"],
            len(c["sidecar_health"]["missing_glyph_scenarios"]),
            res["ok"],
        ),
        file=sys.stderr,
    )
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
