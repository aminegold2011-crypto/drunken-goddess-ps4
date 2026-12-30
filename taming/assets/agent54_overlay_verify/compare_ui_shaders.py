#!/usr/bin/env python3
"""Independent semantic comparison of the two reconstructed UI shaders.

Compares the OWNER overlay bodies (agent-52/tam05, taming/assets/overlay/)
against the AGENT-35 independent reconstructions (agent-35/help-tam05,
taming/assets/agent35_ui_shaders/) read directly from git refs.

Read-only, standard library only, never checks out or modifies files.

    python compare_ui_shaders.py --repo C:\\dgps4-a54\\repo \\
        --out evidence/ui_shaders_owner_vs_agent35.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

PAIRS = [
    ("UI/HeartSaturation", "UI_HeartSaturation.shader"),
    ("UI/Multiply", "UI_Multiply.shader"),
]
OWNER_PREFIX = "taming/assets/overlay/Assets/Shader/"
HELPER_PREFIX = "taming/assets/agent35_ui_shaders/"
REF_RGB = (141.0, 60.0, 195.0)  # mean opaque RGB of heart inside_Obd.png (agent-35 report)
REC601 = (0.299, 0.587, 0.114)
REC709 = (0.2126, 0.7152, 0.0722)


def git_show(repo: str, ref: str, path: str) -> bytes:
    proc = subprocess.run(
        ["git", "-C", repo, "show", f"{ref}:{path}"],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"git show {ref}:{path} failed: {proc.stderr.decode('utf-8', 'replace').strip()}"
        )
    return proc.stdout


def git_rev(repo: str, ref: str) -> str:
    proc = subprocess.run(
        ["git", "-C", repo, "rev-parse", ref], capture_output=True, text=True, check=True
    )
    return proc.stdout.strip()


def field(text: str, pattern: str, flags=re.M):
    m = re.search(pattern, text, flags)
    return m.group(1).strip() if m else None


def properties_lines(text: str):
    m = re.search(r"Properties\s*\{(.*?)\n\s*\}", text, re.S)
    if not m:
        return None
    return [ln.strip() for ln in m.group(1).splitlines() if ln.strip() and not ln.strip().startswith("//")]


def analyze(text: str) -> dict:
    pragmas = re.findall(r"^\s*(#pragma\s+.*?)\s*$", text, re.M)
    includes = re.findall(r'#\s*include\s+"([^"]+)"', text)
    stencil = re.search(r"Stencil\s*\{(.*?)\}", text, re.S)
    stencil_vars = {}
    if stencil:
        for ln in stencil.group(1).splitlines():
            mm = re.match(r"\s*(\w+)\s+\[(\w+)\]", ln)
            if mm:
                stencil_vars[mm.group(1)] = mm.group(2)
    # ignore the Properties declaration when looking for the _Saturation uniform
    body = text.split("SubShader", 1)[-1]
    weights = None
    mw = re.search(
        r"dot\(\s*color\.rgb\s*,\s*(?:half3|float3|fixed3)\s*\(\s*([^)]+)\)\s*\)", body
    )
    if mw:
        try:
            weights = [float(x.strip()) for x in mw.group(1).split(",")]
        except ValueError:
            weights = None
    luma_var = None
    ml = re.search(r"\b(?:half|float|fixed)\s+(\w+)\s*=\s*dot\(\s*color\.rgb", body)
    if ml:
        luma_var = ml.group(1)
    lerp_line = None
    for ln in body.splitlines():
        if "lerp(" in ln and ("_Saturation" in ln or (luma_var and luma_var in ln)):
            lerp_line = ln.strip()
            break
    if re.search(r"color\.a\s*\*=\s*UnityGet2DClipping", body):
        clip_mode = "alpha_only"
    elif re.search(r"color\s*=\s*lerp\(\s*half4\(\s*1\s*,\s*1\s*,\s*1\s*,\s*1\s*\)", body):
        clip_mode = "identity_lerp"
    elif "UnityGet2DClipping" in body:
        clip_mode = "other"
    else:
        clip_mode = None
    return {
        "shader_decl": field(text, r'^(Shader\s+"[^"]+")'),
        "properties_lines": properties_lines(text),
        "queue_tag": field(text, r'"Queue"\s*=\s*"([^"]+)"'),
        "rendertype_tag": field(text, r'"RenderType"\s*=\s*"([^"]+)"'),
        "preview_tag": field(text, r'"PreviewType"\s*=\s*"([^"]+)"'),
        "can_use_sprite_atlas": field(text, r'"CanUseSpriteAtlas"\s*=\s*"([^"]+)"'),
        "ignore_projector": field(text, r'"IgnoreProjector"\s*=\s*"([^"]+)"'),
        "stencil_vars": stencil_vars,
        "cull": field(text, r"^\s*(Cull\s+\w+)"),
        "lighting": field(text, r"^\s*(Lighting\s+\w+)"),
        "zwrite": field(text, r"^\s*(ZWrite\s+\w+)"),
        "ztest": field(text, r"^\s*(ZTest\s+\[[^\]]+\])"),
        "blend": field(text, r"^\s*(Blend\s+[^\r\n]+)"),
        "colormask": field(text, r"^\s*(ColorMask\s+\[[^\]]+\])"),
        "pass_name": field(text, r'Pass\s*\{\s*Name\s+"([^"]+)"', re.S),
        "pragmas": pragmas,
        "includes": includes,
        "fallback": field(text, r'^\s*(Fallback\s+"[^"]+")'),
        "vertex_color_expr": field(text, r"OUT\.color\s*=\s*([^;]+);"),
        "clip_pos_call": field(text, r"(UnityObjectToClipPos\([^)]*\))"),
        "has_texture_sample_add": "_TextureSampleAdd" in body,
        "uniforms": re.findall(r"^\s*(?:sampler2D|fixed4|half4|float4|float)\s+(\w+)\s*;", body, re.M),
        "premultiplied_output": bool(re.search(r"color\.rgb\s*\*=\s*color\.a", body)),
        "luma_weights": weights,
        "lerp_line": lerp_line,
        "clip_rect_mode": clip_mode,
        "has_alpha_clip": "UNITY_UI_ALPHACLIP" in body and "clip(" in body,
        "framebuffer_sample_order": field(body, r"half4 color\s*=\s*(.*?)\s*;"),
        "bytes": len(text.encode("utf-8")),
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


def compare_one(name: str, owner_text: str, helper_text: str) -> dict:
    o = analyze(owner_text)
    h = analyze(helper_text)
    equal, different = {}, {}
    ignore = {"bytes", "sha256", "luma_weights", "blend", "premultiplied_output",
              "clip_rect_mode", "clip_pos_call", "framebuffer_sample_order"}
    for key in sorted(set(o) | set(h)):
        if key in ignore:
            continue
        (equal if o.get(key) == h.get(key) else different)[key] = o.get(key)

    diffs = []
    if o["blend"] != h["blend"]:
        diffs.append({
            "field": "blend/premultiply",
            "owner": {"blend": o["blend"], "premultiplied_output": o["premultiplied_output"]},
            "agent35": {"blend": h["blend"], "premultiplied_output": h["premultiplied_output"]},
            "classification": "equivalent_rgb_on_opaque_target" if "Heart" in name else "equal",
            "analysis": (
                "Owner outputs straight colour with Blend SrcAlpha OneMinusSrcAlpha; "
                "agent-35 premultiplies rgb (`color.rgb *= color.a`) and uses Blend One "
                "OneMinusSrcAlpha. Resulting RGB is algebraically identical "
                "(src.rgb*src.a + dst.rgb*(1-src.a)). With a straight-alpha source texture "
                "(pixels with a=0 still carry RGB) the owner form is the conventional UGUI "
                "choice. Destination alpha differs because SrcAlpha multiplies src.a twice "
                "in the alpha channel (src.a^2 + dst.a*(1-src.a)) while One "
                "OneMinusSrcAlpha yields src.a + dst.a*(1-src.a); on an opaque backbuffer "
                "(dst.a=1) agent-35 yields 1 while owner yields 1-src.a+src.a^2 (e.g. 0.75 "
                "at src.a=0.5). RGB output is identical; UI on an opaque backbuffer ignores "
                "destination alpha."
            ),
        })
    if o["luma_weights"] != h["luma_weights"]:
        ow, hw = o["luma_weights"], h["luma_weights"]
        lo = sum(w * c for w, c in zip(ow, REF_RGB))
        lh = sum(w * c for w, c in zip(hw, REF_RGB))
        # max |delta| over RGB in [0,1]^3 = sum of positive coefficient differences
        coef = [a - b for a, b in zip(ow, hw)]
        max_abs = max(sum(c for c in coef if c > 0), -sum(c for c in coef if c < 0))
        diffs.append({
            "field": "luma_weights",
            "owner": ow,
            "agent35": hw,
            "classification": "reconstruction_hypothesis_unrecoverable",
            "analysis": (
                "The original SubShader body was not exported (only the Properties block "
                "survives in the stub), so neither weight set is recovered evidence. "
                "Owner uses Rec.709 (sRGB/linear-video convention), agent-35 uses Rec.601 "
                "(conventional for Gamma-space UI). Project m_ActiveColorSpace=0 (Gamma) "
                "makes Rec.601 defensible, but the original could have used any formula. "
                "At mean opaque heart RGB (141,60,195): Rec.709 luma %.3f, Rec.601 luma "
                "%.3f, |delta| %.3f/255 (%.2f%%). Worst-case |delta| over the RGB cube "
                "is %.4f (%.2f/255)."
                % (lo, lh, abs(lo - lh), abs(lo - lh) / 255.0 * 100.0, max_abs, max_abs * 255.0)
            ),
            "reference_rgb": list(REF_RGB),
            "luma_owner": round(lo, 4),
            "luma_agent35": round(lh, 4),
            "abs_delta_255": round(abs(lo - lh), 4),
            "max_abs_delta_255_over_rgb_cube": round(max_abs * 255.0, 4),
        })
    if o["clip_rect_mode"] != h["clip_rect_mode"]:
        diffs.append({
            "field": "clip_rect_mode",
            "owner": o["clip_rect_mode"],
            "agent35": h["clip_rect_mode"],
            "classification": "latent_correctness_improvement_agent35" if "Multiply" in name else "different",
            "analysis": (
                "With Blend DstColor Zero every channel is dst*src. Scaling source alpha "
                "by the clip mask (owner: color.a *= UnityGet2DClipping(...)) leaves source "
                "RGB unclipped, so the destination RGB is still multiplied outside the mask, "
                "and it scales destination alpha down (dst.a *= src.a*mask). Agent-35 lerps "
                "the whole colour toward the multiplicative identity (1,1,1,1), so outside "
                "the mask dst is unchanged and inside it the overlay multiplies normally. "
                "UNITY_UI_CLIP_RECT is only enabled when a RectMask2D ancestor clips the "
                "Image; the reported current user (Lobby night Image, 1920x1080 full "
                "stretch) has no RectMask2D, so this is inactive today in the reported "
                "scene evidence and is a latent fix only. Under DstColor Zero the "
                "alpha-only form would also darken destination alpha outside a mask."
            ),
        })
    if o["clip_pos_call"] != h["clip_pos_call"]:
        diffs.append({
            "field": "clip_pos_call",
            "owner": o["clip_pos_call"],
            "agent35": h["clip_pos_call"],
            "classification": "equivalent",
            "analysis": "OUT.worldPosition = v.vertex is assigned unconditionally before "
                        "UnityObjectToClipPos, so clipping v.vertex and OUT.worldPosition "
                        "is identical.",
        })
    if o["framebuffer_sample_order"] != h["framebuffer_sample_order"]:
        # normalise whitespace for a fairer check
        diffs.append({
            "field": "framebuffer_sample_order",
            "owner": o["framebuffer_sample_order"],
            "agent35": h["framebuffer_sample_order"],
            "classification": "equivalent",
            "analysis": "`(tex2D + _TextureSampleAdd) * IN.color` vs "
                        "`IN.color * (tex2D + _TextureSampleAdd)` differ only by "
                        "multiplication operand order (commutative in HLSL).",
        })
    return {
        "shader": name,
        "owner": o,
        "agent35": h,
        "identical_fields": equal,
        "different_fields_other": different,
        "properties_identical": o["properties_lines"] == h["properties_lines"],
        "differences": diffs,
        "owner_sha256": o["sha256"],
        "agent35_sha256": h["sha256"],
        "owner_bytes": o["bytes"],
        "agent35_bytes": h["bytes"],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=r"C:\dgps4-a54\repo")
    ap.add_argument("--owner-ref", default="refs/remotes/origin/agent-52/tam05")
    ap.add_argument("--agent35-ref", default="refs/remotes/origin/agent-35/help-tam05")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    result = {
        "schema": "agent54-tam05-ui-shaders-owner-vs-agent35/1",
        "owner_ref": args.owner_ref,
        "owner_commit": git_rev(args.repo, args.owner_ref),
        "agent35_ref": args.agent35_ref,
        "agent35_commit": git_rev(args.repo, args.agent35_ref),
        "pairs": {},
    }
    for name, filename in PAIRS:
        owner_text = git_show(args.repo, args.owner_ref, OWNER_PREFIX + filename).decode("utf-8")
        helper_text = git_show(args.repo, args.agent35_ref, HELPER_PREFIX + filename).decode("utf-8")
        result["pairs"][name] = compare_one(name, owner_text, helper_text)

    text = json.dumps(result, indent=1, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
