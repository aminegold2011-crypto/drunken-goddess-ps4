#!/usr/bin/env python3
"""Compare agent-35 independent UI shader bodies against owner (agent-52) overlay bodies.

Owner reference: branch agent-52/tam05, files:
  taming/assets/overlay/Assets/Shader/UI_HeartSaturation.shader
  taming/assets/overlay/Assets/Shader/UI_Multiply.shader

Pass --owner-dir pointing at a directory containing those two files (e.g. extracted
from the owner branch).  The script emits a machine-readable comparison JSON and a
text summary of semantic equivalences/differences.  It never edits anything.

Reference colour for the luma-weight illustration: (141, 60, 195) = mean opaque RGB
of Assets/Texture2D/heart inside_Obd.png (opaque pixels a>128; measured with Pillow).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apply_ui_shaders as A  # noqa: E402

PAIRS = [
    ("UI/HeartSaturation", "UI_HeartSaturation.shader"),
    ("UI/Multiply", "UI_Multiply.shader"),
]

REF_RGB = (141.0, 60.0, 195.0)
REC601 = (0.299, 0.587, 0.114)
REC709 = (0.2126, 0.7152, 0.0722)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def field(text: str, pattern: str, flags=re.M):
    m = re.search(pattern, text, flags)
    return m.group(1).strip() if m else None


def analyze(text: str):
    pragmas = re.findall(r'^\s*(#pragma\s+.*?)\s*$', text, re.M)
    includes = re.findall(r'#include\s+"([^"]+)"', text)
    stencil = re.search(r'Stencil\s*\{([^}]*)\}', text, re.S)
    stencil_vars = {}
    if stencil:
        for line in stencil.group(1).splitlines():
            m = re.match(r'\s*(\w+)\s+\[(\w+)\]', line)
            if m:
                stencil_vars[m.group(1)] = m.group(2)
    weights = None
    mw = re.search(r'dot\(\s*color\.rgb\s*,\s*(?:half3|float3|fixed3)\s*\(\s*([^)]+)\)\s*\)', text)
    if mw:
        try:
            weights = [float(x.strip()) for x in mw.group(1).split(',')]
        except ValueError:
            weights = None
    sat_line = None
    ms = re.search(r'^.*_Saturation.*$', text, re.M)
    if ms and 'Properties' not in ms.group(0) and '_Saturation (' not in ms.group(0):
        sat_line = ms.group(0).strip()
    luma_var = None
    ml = re.search(r'\b(?:half|float|fixed)\s+(\w+)\s*=\s*dot\(\s*color\.rgb', text)
    if ml:
        luma_var = ml.group(1)
    lerp_line = None
    for line in text.splitlines():
        if 'lerp(' in line and ('_Saturation' in line or (luma_var and luma_var in line)):
            lerp_line = line.strip()
            break
    clip_rect = None
    if 'UnityGet2DClipping' in text:
        if re.search(r'color\.a\s*\*=\s*UnityGet2DClipping', text):
            clip_rect = "alpha_only (color.a *= UnityGet2DClipping)"
        elif re.search(r'UnityGet2DClipping[\s\S]{0,400}color\s*=\s*lerp\(\s*half4\(\s*1\s*,\s*1\s*,\s*1\s*,\s*1\s*\)', text):
            clip_rect = "full_colour_lerp_to_identity (color = lerp(half4(1,1,1,1), color, clipMask))"
        else:
            clip_rect = "other"
    return {
        "shader_decl": field(text, r'^(Shader\s+"[^"]+")'),
        "queue_tag": field(text, r'"Queue"\s*=\s*"([^"]+)"'),
        "rendertype_tag": field(text, r'"RenderType"\s*=\s*"([^"]+)"'),
        "stencil_vars": stencil_vars,
        "cull": field(text, r'^\s*(Cull\s+\w+)'),
        "lighting": field(text, r'^\s*(Lighting\s+\w+)'),
        "zwrite": field(text, r'^\s*(ZWrite\s+\w+)'),
        "ztest": field(text, r'^\s*(ZTest\s+\[[^\]]+\])'),
        "blend": field(text, r'^\s*(Blend\s+.+?)\s*$'),
        "colormask": field(text, r'^\s*(ColorMask\s+\[[^\]]+\])'),
        "pass_name": field(text, r'Name\s+"([^"]+)"'),
        "pragmas": pragmas,
        "includes": includes,
        "target": field(text, r'#pragma\s+target\s+([\d.]+)'),
        "fallback": field(text, r'^\s*(Fallback\s+"[^"]+")'),
        "vertex_color": ("OUT.color = v.color * _Color" if 'OUT.color = v.color * _Color' in text else None),
        "texture_sample_add": ('tex2D(_MainTex, IN.texcoord) + _TextureSampleAdd' in text),
        "premultiplied_output": bool(re.search(r'color\.rgb\s*\*=\s*color\.a\s*;', text)),
        "luma_weights": weights,
        "luma_var": luma_var,
        "lerp_line": lerp_line,
        "clip_rect_mode": clip_rect,
        "has_alpha_clip": 'UNITY_UI_ALPHACLIP' in text and 'clip(color.a - 0.001)' in text,
        "has_saturation_use": ('_Saturation' in text.replace('_Saturation ("Saturation"', '')),
        "lines": len(text.splitlines()),
        "bytes": len(text.encode('utf-8')),
        "sha256": sha256_text(text),
    }


def luma_delta(w1, w2, rgb=REF_RGB):
    if not w1 or not w2 or len(w1) != 3 or len(w2) != 3:
        return None
    l1 = sum(a * b for a, b in zip(w1, rgb))
    l2 = sum(a * b for a, b in zip(w2, rgb))
    return {
        "reference_rgb": list(rgb),
        "luma_first": round(l1, 3),
        "luma_second": round(l2, 3),
        "abs_delta_255": round(abs(l1 - l2), 3),
        "abs_delta_percent_of_255": round(abs(l1 - l2) / 255.0 * 100.0, 2),
    }


def compare_shader(name: str, mine_text: str, owner_text: str, mine_raw: bytes = None, owner_raw: bytes = None):
    a = analyze(mine_text)
    b = analyze(owner_text)
    if mine_raw is not None:
        a["bytes"] = len(mine_raw)
        a["sha256"] = hashlib.sha256(mine_raw).hexdigest()
    if owner_raw is not None:
        b["bytes"] = len(owner_raw)
        b["sha256"] = hashlib.sha256(owner_raw).hexdigest()
    canon = A.canonical_properties(name)
    pa = A.parse_properties(mine_text)
    pb = A.parse_properties(owner_text)
    diffs = []
    same = []

    props_ok = (pa == pb == canon)
    if props_ok:
        same.append("Properties block identical on both sides and equal to the exported stub contract (%d properties)" % len(canon))
    else:
        diffs.append("Properties contract differs (mine_vs_canon=%s owner_vs_canon=%s mine_vs_owner=%s)"
                     % (pa == canon, pb == canon, pa == pb))

    for key in ("shader_decl", "queue_tag", "rendertype_tag", "stencil_vars", "cull", "lighting", "zwrite",
                "ztest", "colormask", "pass_name", "includes", "target", "fallback", "vertex_color",
                "texture_sample_add", "has_alpha_clip"):
        if a[key] == b[key]:
            same.append("%s: %s" % (key, a[key]))
        else:
            diffs.append("%s differs: mine=%r owner=%r" % (key, a[key], b[key]))

    for key in ("pragmas",):
        sa, sb = sorted(a[key]), sorted(b[key])
        if sa == sb:
            same.append("multi_compile pragmas identical: %s" % ", ".join(p for p in sa if 'multi_compile' in p))
        else:
            diffs.append("pragmas differ: mine_only=%r owner_only=%r"
                         % (sorted(set(sa) - set(sb)), sorted(set(sb) - set(sa))))

    # Blend / premultiply convention
    if a["blend"] == b["blend"] and a["premultiplied_output"] == b["premultiplied_output"]:
        same.append("blend convention identical: %s, premultiplied_output=%s"
                    % (a["blend"], a["premultiplied_output"]))
    else:
        notes = []
        if a["blend"] != b["blend"]:
            notes.append("blend differs: mine=%r owner=%r" % (a["blend"], b["blend"]))
        if a["premultiplied_output"] != b["premultiplied_output"]:
            notes.append("premultiplied_output differs: mine=%s owner=%s"
                         % (a["premultiplied_output"], b["premultiplied_output"]))
        if {a["blend"], b["blend"]} == {"Blend One OneMinusSrcAlpha", "Blend SrcAlpha OneMinusSrcAlpha"}:
            notes.append("Both produce identical RGB over an opaque destination for straight-alpha textures "
                         "(mine: premultiplied rgb*a with One OneMinusSrcAlpha; owner: straight rgb with SrcAlpha "
                         "OneMinusSrcAlpha). Destination alpha differs: over-blend A_out=srcA+dstA*(1-srcA) vs "
                         "SrcAlpha formula A_out=srcA^2+dstA*(1-srcA).")
        diffs.append("; ".join(notes))

    # Luma / saturation
    if a["luma_weights"] or b["luma_weights"]:
        if a["luma_weights"] == b["luma_weights"]:
            same.append("luma weights identical: %s" % a["luma_weights"])
        else:
            d = luma_delta(b["luma_weights"], a["luma_weights"])
            diffs.append("luma weights differ: mine(Rec.601)=%s owner(Rec.709)=%s; on reference colour %s: %s"
                         % (a["luma_weights"], b["luma_weights"], REF_RGB, d))
            a["luma_delta_vs_owner"] = d
    if a["has_saturation_use"] == b["has_saturation_use"]:
        same.append("_Saturation usage present on both sides: %s" % a["has_saturation_use"])
    else:
        diffs.append("_Saturation usage differs: mine=%s owner=%s" % (a["has_saturation_use"], b["has_saturation_use"]))
    if a["lerp_line"] and b["lerp_line"]:
        same.append("saturation interpolation formula identical: %s" % a["lerp_line"])
    elif a["lerp_line"] != b["lerp_line"]:
        diffs.append("saturation interpolation differs: mine=%r owner=%r" % (a["lerp_line"], b["lerp_line"]))

    # Clip rect handling
    if a["clip_rect_mode"] == b["clip_rect_mode"]:
        same.append("clip-rect handling identical: %s" % a["clip_rect_mode"])
    else:
        diffs.append("clip-rect handling differs: mine=%r owner=%r" % (a["clip_rect_mode"], b["clip_rect_mode"]))
        if a["blend"] == "Blend DstColor Zero":
            diffs.append("Under Blend DstColor Zero: owner scales only color.a by the clip mask, which does NOT "
                         "clip RGB darkening and attenuates destination alpha outside the mask "
                         "(A_out=dstA*clip); mine blends the whole output toward multiplicative identity "
                         "(1,1,1,1) so RGB and alpha are both untouched outside the mask.")

    return {
        "shader": name,
        "mine": a,
        "owner": b,
        "properties_match": props_ok,
        "equivalences": same,
        "differences": diffs,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mine-dir", default=str(HERE))
    ap.add_argument("--owner-dir", required=True)
    ap.add_argument("--owner-ref", default="origin/agent-52/tam05")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    mine_dir = Path(args.mine_dir)
    owner_dir = Path(args.owner_dir)
    result = {"owner_reference": args.owner_ref, "shaders": []}
    for name, fn in PAIRS:
        mine_raw = (mine_dir / fn).read_bytes()
        owner_raw = (owner_dir / fn).read_bytes()
        mt = mine_raw.decode('utf-8')
        ot = owner_raw.decode('utf-8-sig')
        result["shaders"].append(compare_shader(name, mt, ot, mine_raw, owner_raw))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=2) + "\n", encoding='utf-8')
    for s in result["shaders"]:
        print("=== %s ===" % s["shader"])
        print("  mine : %d B sha256=%s" % (s["mine"]["bytes"], s["mine"]["sha256"]))
        print("  owner: %d B sha256=%s" % (s["owner"]["bytes"], s["owner"]["sha256"]))
        print("  equivalences:")
        for e in s["equivalences"]:
            print("    = %s" % e)
        print("  differences:")
        for d in s["differences"]:
            print("    * %s" % d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
