#!/usr/bin/env python3
"""Generate tools/ps4/texture_upload_golden.json from the native probe DLL.

The golden vectors pin, for every unique converted texture shape in
``analysis/bundle/manifest.json`` (format, sRGB flag, width, height, mip count,
linear pitch), the full ``GnmTexture`` descriptor + per-mip geometry reported by
the patched-OpenGNM native probe (``gnm_probe_texture2``) for both production
tiling hints: ``GNM_TM_THIN_1D_THIN`` (13) and ``GNM_TM_THIN_2D_THIN`` (14).

The tool also cross-checks every generated native plan against the pure-Python
planner in ``tools/ps4/texture_upload_validate.py`` before writing the file, so
a regenerated golden can never silently disagree with the validator.

Usage:

  python tools/ps4/texture_probe/gen_golden.py \
      --dll C:\\Users\\RDP\\AppData\\Local\\Temp\\opencode\\gnm_build\\gnm_texture_probe.dll
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import texture_upload_validate as tuv  # noqa: E402

SCHEMA = "dgps4.texture_upload_golden/1"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        while True:
            b = fh.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dll", required=True, help="patched OpenGNM probe DLL (gnm_texture_probe.dll)")
    ap.add_argument("--manifest", default=str(REPO_ROOT / "analysis" / "bundle" / "manifest.json"))
    ap.add_argument("--out", default=str(HERE.parent / "texture_upload_golden.json"))
    ap.add_argument("--indent", type=int, default=None,
                    help="indent JSON (default compact separators for a small committed file)")
    args = ap.parse_args(argv)

    manifest_path = Path(args.manifest)
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    textures = tuv.manifest_textures(manifest)

    grouped = {}
    for e in textures:
        key, tight = tuv.validate_entry_metadata(e)
        g = grouped.get(key)
        if g is None:
            g = grouped[key] = {"count": 0, "example": e["path"], "tight": 0}
        g["count"] += 1
        g["tight"] += tight

    probe = tuv.NativeProbe(args.dll)
    shapes = []
    totals = {"tight": 0, "thin1d": 0, "thin2d": 0}
    for key in sorted(grouped):
        fmt, srgb, w, h, mips, pitch_in = key
        g = grouped[key]
        plans = {}
        for name in ("thin1d", "thin2d"):
            tm = tuv.TILEMODE_NAMES[name]
            native = probe.probe(fmt, srgb, w, h, mips, tm, 0, pitch_in)
            py_plan = tuv.plan_texture(fmt, srgb, w, h, mips, tm, pitch_in)
            diffs = tuv.diff_probe_dicts(native, tuv.probe_plan_dict(py_plan))
            if diffs:
                raise SystemExit(
                    "FATAL: native probe vs Python planner mismatch for %s %s: %s"
                    % (tuv.shape_label(key), name, "; ".join(diffs[:5])))
            plans[name] = native
            totals[name] += native["size"] * g["count"]
        totals["tight"] += g["tight"]
        shapes.append({
            "fmt": fmt,
            "srgb": srgb,
            "width": w,
            "height": h,
            "mips": mips,
            "pitch": pitch_in,
            "count": g["count"],
            "example": g["example"],
            "plans": plans,
        })

    report = tuv.validate_corpus(manifest, None, manifest_sha)
    assert report["ok"], report["errors"][:3]
    for name in ("tight", "thin1d", "thin2d"):
        got = report["totals"][{"tight": "tight_bytes", "thin1d": "thin1d_bytes",
                                "thin2d": "thin2d_bytes"}[name]]
        assert got == totals[name], (name, got, totals[name])

    doc = {
        "schema": SCHEMA,
        "source_manifest": "analysis/bundle/manifest.json",
        "source_manifest_sha256": manifest_sha,
        "reference": {
            "open_gnm_pin": tuv.OPEN_GNM_PIN,
            "open_gnm_patches": tuv.OPEN_GNM_PATCHES,
            "probe_source": "tools/ps4/texture_probe/gnm_texture_probe.c",
            "probe_source_sha256": sha256_file(HERE / "gnm_texture_probe.c"),
            "probe_dll_sha256": sha256_file(Path(args.dll)),
            "probe_function": "gnm_probe_texture2",
            "create_info_numfragments": 0,
            "base_address_reference": "0x10000000",
            "tilemode_names": tuv.TILEMODE_NAMES,
            "note": (
                "Host-side reference from pinned OpenGNM 4b295ca with the five "
                "documented BCn geometry fixes in apply_gnm_fix.py; not console "
                "hardware evidence. Each shape lists the full probe struct for "
                "THIN_1D_THIN (13) and THIN_2D_THIN (14) with numfragments=0."),
        },
        "shape_count": len(shapes),
        "entry_count": len(textures),
        "totals": totals,
        "shapes": shapes,
    }
    if args.indent is not None:
        text = json.dumps(doc, indent=args.indent) + "\n"
    else:
        text = json.dumps(doc, separators=(",", ":")) + "\n"
    out = Path(args.out)
    out.write_text(text, encoding="utf-8", newline="\n")
    print("wrote %s bytes=%d sha256=%s shapes=%d entries=%d" % (
        out, len(text.encode("utf-8")), hashlib.sha256(text.encode("utf-8")).hexdigest(),
        len(shapes), len(textures)))
    print("totals: tight=%d thin1d=%d thin2d=%d" % (totals["tight"], totals["thin1d"], totals["thin2d"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
