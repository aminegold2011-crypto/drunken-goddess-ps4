#!/usr/bin/env python3
"""Deterministic audit of recovered UMG widget animations (p18 helper agent-33).

Reads only committed derived layout JSON under
analysis/ui/layouts/widgets/**/*.json (101 extracted widget documents, 1,028
widgets). No game binaries or original assets are needed.

Commands (run from the repository root):

  python tools/ui/p18_agent33_animation_audit.py audit --repo . \
      --out analysis/ui/runtime/p18_agent33_animation_audit.json
  python tools/ui/p18_agent33_animation_audit.py check --repo .

The audit quantifies the recovered MovieScene animation inventory and the
animation playback gaps closed by agent-33's helper slice in
src/ui/flow/ui_animation.{h,cpp} and src/ui/runtime/ui_screen_runtime.{h,cpp}:

  * 7 scale-only 2D transform sections skipped by the pre-fix parser
  * 14 UserWidget-root bindings (is_root_widget) unresolved to widget names
  * RenderOpacity tracks on widgets authored with render_opacity == 0.0
  * BlurStrength keys (3 tracks) and ByteTrack visibility keys (3 tracks)
  * Shear channels (all recovered key values are 0) and single-channel curves
  * interpolation modes, tangents, easing refs, tick resolution, playback range
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
import os
import sys
from pathlib import Path

SCHEMA = "dgps4.p18.agent33.animation_audit/1"
LAYOUT_GLOB = os.path.join("analysis", "ui", "layouts", "widgets", "**", "*.json")


def repo_root_arg(value: str) -> Path:
    root = Path(value).resolve()
    if not (root / "analysis" / "ui" / "layouts" / "widgets").is_dir():
        raise SystemExit(f"not a repo root (missing analysis/ui/layouts/widgets): {root}")
    return root


def as_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def channel_curves(channels: dict):
    """Flatten a section channels dict into (channel_name, curve_index, curve)."""
    for name in sorted(channels.keys()):
        arr = channels.get(name)
        if not isinstance(arr, list):
            continue
        for idx, curve in enumerate(arr):
            if isinstance(curve, dict):
                yield name, idx, curve


def curve_keys(curve: dict):
    keys = curve.get("keys")
    return keys if isinstance(keys, list) else []


def curve_tick(curve: dict):
    tick = curve.get("tick_resolution")
    if isinstance(tick, (int, float)):
        return int(tick)
    return 60000


def build_audit(repo: Path) -> dict:
    files = sorted(glob.glob(str(repo / LAYOUT_GLOB), recursive=True))
    layouts = 0
    widgets_total = 0
    animated_layouts = []
    animations_total = 0
    empty_animations = []
    bindings_total = 0

    track_classes = collections.Counter()
    float_properties = collections.Counter()
    transform_sections = 0
    transform_channel_presence = collections.Counter()
    transform_combo = collections.Counter()
    scale_only_sections = []
    single_channel_curves = []
    shear_nonzero_values = 0
    shear_widget_nonzero = 0
    widgets_with_render_transform = 0

    root_bindings = []
    root_binding_track_targets = 0
    unresolvable_targets = []

    base_zero_tracks = []
    base_zero_distinct = set()
    blur_tracks = []
    visibility_tracks = []
    opacity_tracks = 0

    interp_modes = collections.Counter()
    tangent_modes = collections.Counter()
    keys_total = 0
    keys_with_tangent_fields = 0
    easing_refs = collections.Counter()
    tick_resolutions = collections.Counter()
    tick_channels = 0
    playback_bounds = collections.Counter()
    playback_ranges = []

    for path in files:
        with open(path, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
        layouts += 1
        asset = doc.get("asset_name", "")
        widgets = doc.get("widgets", []) or []
        widgets_total += len(widgets)
        name_to_widget = {}
        for w in widgets:
            wn = w.get("name", "")
            if wn:
                name_to_widget.setdefault(wn, w)
            wp = w.get("path", "")
            if wp:
                name_to_widget.setdefault(wp, w)
            if "render_transform" in w and isinstance(w["render_transform"], dict):
                widgets_with_render_transform += 1
            props = w.get("properties") or {}
            rt = props.get("RenderTransform") if isinstance(props, dict) else None
            if isinstance(rt, dict):
                sh = rt.get("Shear")
                if isinstance(sh, dict) and (
                    abs(as_float(sh.get("X"))) > 1e-9 or abs(as_float(sh.get("Y"))) > 1e-9
                ):
                    shear_widget_nonzero += 1
        root_widget = doc.get("root_widget") or (widgets[0].get("name", "") if widgets else "")
        if root_widget in name_to_widget:
            name_to_widget.setdefault(f"__root__:{root_widget}", name_to_widget[root_widget])

        anims = doc.get("animations", []) or []
        if anims:
            animated_layouts.append(asset)
        for a in anims:
            animations_total += 1
            aname = a.get("name", "")
            pr = a.get("playback_range") or {}
            playback_bounds[f"{pr.get('start_bound')}->{pr.get('end_bound')}"] += 1
            playback_ranges.append(
                int(round(as_float(pr.get("end_frame")) - as_float(pr.get("start_frame"))))
            )
            root_names = set()
            for ab in a.get("animation_bindings", []) or []:
                if ab.get("is_root_widget"):
                    rn = ab.get("widget_name", "")
                    if rn:
                        root_names.add(rn)
            anim_bindings = a.get("bindings", []) or []
            bindings_total += len(anim_bindings)
            track_count = 0
            for b in anim_bindings:
                raw_target = b.get("widget_name", "")
                target = raw_target
                if target not in name_to_widget and target in root_names and root_widget:
                    root_bindings.append(
                        {
                            "asset": asset,
                            "animation": aname,
                            "binding_widget_name": raw_target,
                            "mapped_widget": root_widget,
                        }
                    )
                    target = root_widget
                if target not in name_to_widget and raw_target:
                    unresolvable_targets.append(
                        {"asset": asset, "animation": aname, "widget": raw_target}
                    )
                target_widget = name_to_widget.get(target, {})
                base_opacity = as_float(target_widget.get("render_opacity", 1.0), 1.0)
                for tr in b.get("tracks", []) or []:
                    tclass = tr.get("class", "")
                    track_classes[tclass] += 1
                    prop = ((tr.get("property_binding") or {}).get("property_name") or "")
                    for sec in tr.get("sections", []) or []:
                        channels = sec.get("channels") or {}
                        easing = sec.get("easing") or {}
                        if isinstance(easing, dict) and easing:
                            for fld in ("ease_in", "ease_out"):
                                ev = easing.get(fld)
                                if isinstance(ev, dict) and ev.get("name"):
                                    easing_refs[f"{fld}:{ev['name']}"] += 1
                        has_any_track = False
                        for cname, cidx, curve in channel_curves(channels):
                            keys = curve_keys(curve)
                            if not keys:
                                continue
                            has_any_track = True
                            tick_resolutions[curve_tick(curve)] += 1
                            tick_channels += 1
                            if cname == "Shear":
                                for k in keys:
                                    if abs(as_float(k.get("value"))) > 1e-9:
                                        shear_nonzero_values += 1
                            if cname in ("Translation", "Scale", "Shear"):
                                arr = channels.get(cname) or []
                                if cidx == 0 and len(arr) == 1:
                                    single_channel_curves.append(
                                        {
                                            "asset": asset,
                                            "animation": aname,
                                            "widget": target,
                                            "class": tclass,
                                            "channel": cname,
                                            "channels_in_group": 1,
                                        }
                                    )
                            for k in keys:
                                keys_total += 1
                                im = k.get("interp_mode")
                                if im is not None:
                                    interp_modes[str(im)] += 1
                                tm = k.get("tangent_mode")
                                if tm is not None:
                                    tangent_modes[str(tm)] += 1
                                if "leave_tangent" in k or "arrive_tangent" in k:
                                    keys_with_tangent_fields += 1
                        if not has_any_track:
                            continue
                        if tclass == "MovieScene2DTransformTrack":
                            transform_sections += 1
                            track_count += 1
                            present = [
                                n
                                for n in ("Translation", "Rotation", "Scale", "Shear")
                                if any(channel_curves({n: channels.get(n)}))
                            ]
                            transform_channel_presence.update(present)
                            transform_combo["+".join(present)] += 1
                            if "Translation" not in present:
                                sx = (channels.get("Scale") or [{}])[0].get("keys") or []
                                sy = (channels.get("Scale") or [{}, {}])[1].get("keys") if len(channels.get("Scale") or []) > 1 else []
                                scale_only_sections.append(
                                    {
                                        "asset": asset,
                                        "animation": aname,
                                        "widget": target,
                                        "channels": present,
                                        "scale_x_first_last": [
                                            as_float(sx[0].get("value")) if sx else None,
                                            as_float(sx[-1].get("value")) if sx else None,
                                        ],
                                        "scale_y_first_last": [
                                            as_float(sy[0].get("value")) if sy else None,
                                            as_float(sy[-1].get("value")) if sy else None,
                                        ],
                                        "scale_x_keys": len(sx),
                                        "interp": sorted(
                                            {str(k.get("interp_mode")) for k in sx}
                                        ),
                                    }
                                )
                        elif tclass == "MovieSceneFloatTrack":
                            float_properties[prop] += 1
                            track_count += 1
                            if prop == "RenderOpacity":
                                opacity_tracks += 1
                                if base_opacity <= 0.0:
                                    curves = []
                                    for cn, ci, curve in channel_curves(channels):
                                        ks = curve_keys(curve)
                                        curves.append(
                                            {
                                                "channel": cn,
                                                "keys": len(ks),
                                                "first_frame": ks[0].get("frame") if ks else None,
                                                "last_frame": ks[-1].get("frame") if ks else None,
                                                "min": min((as_float(k.get("value")) for k in ks), default=None),
                                                "max": max((as_float(k.get("value")) for k in ks), default=None),
                                            }
                                        )
                                    base_zero_tracks.append(
                                        {
                                            "asset": asset,
                                            "animation": aname,
                                            "widget": target,
                                            "base_render_opacity": base_opacity,
                                            "curves": curves,
                                        }
                                    )
                                    base_zero_distinct.add((asset, target))
                            elif prop == "BlurStrength":
                                curves = []
                                for cn, ci, curve in channel_curves(channels):
                                    ks = curve_keys(curve)
                                    curves.append(
                                        {
                                            "channel": cn,
                                            "keys": len(ks),
                                            "frames": [k.get("frame") for k in ks],
                                            "values": [as_float(k.get("value")) for k in ks],
                                        }
                                    )
                                blur_tracks.append(
                                    {
                                        "asset": asset,
                                        "animation": aname,
                                        "widget": target,
                                        "base_blur_strength": as_float(
                                            (target_widget.get("properties") or {}).get(
                                                "BlurStrength", 0.0
                                            )
                                        ),
                                        "curves": curves,
                                    }
                                )
                        elif tclass == "MovieSceneByteTrack":
                            track_count += 1
                            curves = []
                            for cn, ci, curve in channel_curves(channels):
                                ks = curve_keys(curve)
                                curves.append(
                                    {
                                        "channel": cn,
                                        "keys": len(ks),
                                        "frames": [k.get("frame") for k in ks],
                                        "values": [int(as_float(k.get("value"))) for k in ks],
                                    }
                                )
                            visibility_tracks.append(
                                {
                                    "asset": asset,
                                    "animation": aname,
                                    "widget": target,
                                    "property": prop,
                                    "curves": curves,
                                }
                            )
            if track_count == 0:
                empty_animations.append({"asset": asset, "animation": aname})

    audit = {
        "schema": SCHEMA,
        "source": "analysis/ui/layouts/widgets/**/*.json (committed derived layout JSON only)",
        "layouts": layouts,
        "widgets": widgets_total,
        "animated_layouts": len(animated_layouts),
        "animated_layout_names": sorted(animated_layouts),
        "animations": animations_total,
        "bindings": bindings_total,
        "empty_animations": empty_animations,
        "track_classes": dict(sorted(track_classes.items())),
        "float_properties": dict(sorted(float_properties.items())),
        "opacity_tracks": opacity_tracks,
        "blur_strength_tracks_count": len(blur_tracks),
        "transform_sections": transform_sections,
        "visibility_tracks_count": len(visibility_tracks),
        "transform_channel_presence": dict(sorted(transform_channel_presence.items())),
        "transform_channel_combos": dict(sorted(transform_combo.items())),
        "scale_only_transform_sections": {
            "count": len(scale_only_sections),
            "entries": scale_only_sections,
        },
        "single_channel_transform_curves": single_channel_curves,
        "shear": {
            "sections_with_shear_channel": transform_channel_presence.get("Shear", 0),
            "nonzero_key_values": shear_nonzero_values,
            "widgets_with_nonzero_render_transform_shear_properties": shear_widget_nonzero,
            "widgets_with_render_transform": widgets_with_render_transform,
            "renderer_support": "RenderTransformData in src/ui/runtime/ui_types.h has no shear fields; all recovered values are 0",
        },
        "root_userwidget_bindings": {
            "count": len(root_bindings),
            "entries": root_bindings,
        },
        "unresolvable_track_targets": unresolvable_targets,
        "render_opacity_on_base_zero": {
            "track_count": len(base_zero_tracks),
            "distinct_widgets": len(base_zero_distinct),
            "entries": base_zero_tracks,
        },
        "blur_strength_tracks": blur_tracks,
        "visibility_tracks": visibility_tracks,
        "interpolation": {
            "keys_total": keys_total,
            "interp_modes": dict(sorted(interp_modes.items())),
            "tangent_modes": dict(sorted(tangent_modes.items())),
            "keys_with_tangent_fields": keys_with_tangent_fields,
            "easing_refs": dict(sorted(easing_refs.items())),
        },
        "tick_resolution": {
            "channels": tick_channels,
            "values": {str(k): v for k, v in sorted(tick_resolutions.items())},
        },
        "playback_range": {
            "bounds": dict(sorted(playback_bounds.items())),
            "min_ticks": min(playback_ranges) if playback_ranges else 0,
            "max_ticks": max(playback_ranges) if playback_ranges else 0,
        },
    }
    return audit


def render(audit: dict) -> str:
    return json.dumps(audit, indent=2, sort_keys=False) + "\n"


def cmd_audit(args) -> int:
    repo = repo_root_arg(args.repo)
    text = render(build_audit(repo))
    out = Path(args.out)
    if not out.is_absolute():
        out = repo / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    audit = json.loads(text)
    print(
        "p18_agent33_animation_audit: layouts=%d widgets=%d animated=%d animations=%d "
        "scale_only=%d root_bindings=%d base_zero_opacity=%d blur=%d visibility=%d "
        "unresolvable=%d"
        % (
            audit["layouts"],
            audit["widgets"],
            audit["animated_layouts"],
            audit["animations"],
            audit["scale_only_transform_sections"]["count"],
            audit["root_userwidget_bindings"]["count"],
            audit["render_opacity_on_base_zero"]["track_count"],
            audit["blur_strength_tracks_count"],
            audit["visibility_tracks_count"],
            len(audit["unresolvable_track_targets"]),
        )
    )
    print(f"wrote {out} ({len(text.encode('utf-8'))} bytes, sha256 {digest})")
    return 0


def cmd_check(args) -> int:
    repo = repo_root_arg(args.repo)
    text = render(build_audit(repo))
    out = Path(args.out)
    if not out.is_absolute():
        out = repo / out
    if not out.is_file():
        print(f"FAIL: missing {out}")
        return 1
    existing = out.read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if existing != text:
        print(f"FAIL: {out} is out of date (expected sha256 {digest})")
        return 1
    print(f"OK: {out} matches fresh audit ({len(text.encode('utf-8'))} bytes, sha256 {digest})")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name, fn in (("audit", cmd_audit), ("check", cmd_check)):
        p = sub.add_parser(name)
        p.add_argument("--repo", default=".")
        p.add_argument(
            "--out", default="analysis/ui/runtime/p18_agent33_animation_audit.json"
        )
        p.set_defaults(func=fn)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
