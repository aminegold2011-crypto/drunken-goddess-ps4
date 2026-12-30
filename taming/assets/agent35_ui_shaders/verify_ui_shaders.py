#!/usr/bin/env python3
"""Static contract/state verification for agent-35 UI/HeartSaturation + UI/Multiply.

Checks, on a Unity project tree (baseline stub export or patched):
  * shader files, .meta GUIDs, material m_Shader references and property contracts;
  * forbidden legacy Sprite/Spine properties are absent from the shader Properties;
  * static render-state/semantic assertions of the agent-35 reconstructions;
  * material values and Reception.unity / Lobby.unity usage evidence (GUID-agnostic);
  * optional script-usage evidence (needs a real-script export, e.g. run 52768422933).

Modes:
  --mode stub     both shaders must still be the exported DummyShaderTextExporter stubs
  --mode applied  both shaders must equal the agent-35 deliverable bodies
  --mode any      either state accepted (contract checks always run)

Exit code 0 iff no FAIL check.  Unity editor import/compile/render is NOT covered
here and stays PENDING (no Unity 6000.0.85f1 editor/license on agent VMs).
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

ASSET_PAIR = [
    ("UI/HeartSaturation", "Assets/Shader/UI_HeartSaturation.shader", "UI_HeartSaturation.shader"),
    ("UI/Multiply", "Assets/Shader/UI_Multiply.shader", "UI_Multiply.shader"),
]


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_guid_index(assets_dir: Path):
    idx = {}
    for dp, dn, fn in __import__('os').walk(assets_dir):
        for f in fn:
            if f.endswith('.meta'):
                p = Path(dp) / f
                g = A.meta_guid(p)
                if g:
                    idx[g] = str((Path(dp) / f[:-5]).relative_to(assets_dir.parent)).replace('\\', '/')
    return idx


def read_text(p: Path):
    try:
        return p.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return None


def extract_docs(scene_text: str):
    docs = []
    for m in re.finditer(r'--- !u!(\d+) &(-?\d+)\n(.*?)(?=\n--- !u!|\Z)', scene_text, re.S):
        docs.append({"class": m.group(1), "fid": m.group(2), "body": m.group(3)})
    return docs


def find_field(body: str, name: str):
    m = re.search(r'^\s+%s:\s*(.*)$' % re.escape(name), body, re.M)
    return m.group(1).strip() if m else None


def parse_color(val: str):
    if not val:
        return None
    m = re.search(r'r:\s*([-\d.eE]+),\s*g:\s*([-\d.eE]+),\s*b:\s*([-\d.eE]+),\s*a:\s*([-\d.eE]+)', val)
    if not m:
        return None
    return tuple(float(m.group(i)) for i in range(1, 5))


def approx_color(c, expected, tol=1e-4):
    return c is not None and all(abs(a - b) <= tol for a, b in zip(c, expected))


def strip_comments(text: str) -> str:
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    text = re.sub(r'//[^\n]*', '', text)
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--mode", choices=["stub", "applied", "any"], default="any")
    ap.add_argument("--source-dir", default=str(HERE))
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    project = Path(args.project).resolve()
    source_dir = Path(args.source_dir).resolve()
    checks = []

    def add(cid, ok, detail=None, status=None):
        st = status if status else ("PASS" if ok else "FAIL")
        checks.append({"id": cid, "status": st, "detail": detail or {}})

    assets_dir = project / "Assets"
    guids = load_guid_index(assets_dir) if assets_dir.is_dir() else {}
    texts = {}
    shader_states = {}
    material_guids = {}

    # ---- 1. files, metas, materials, state ---------------------------------
    for name, asset_rel, src_name in ASSET_PAIR:
        sp = project / asset_rel
        mp = project / (asset_rel + ".meta")
        srcp = source_dir / src_name
        detail = {"asset": asset_rel}
        ok = True
        if not sp.is_file():
            ok = False
            detail["error"] = "shader file missing"
            add("shader_file[%s]" % name, False, detail)
            continue
        text = read_text(sp)
        texts[name] = text
        detail["sha256"] = sha256_file(sp)
        detail["bytes"] = sp.stat().st_size
        detail["source_sha256"] = sha256_file(srcp) if srcp.is_file() else None
        stub = A.is_dummy_stub(text)
        applied = bool(detail["source_sha256"] and detail["sha256"] == detail["source_sha256"])
        state = "stub" if stub else ("agent35" if applied else "other")
        shader_states[name] = state
        detail["state"] = state
        mg = A.meta_guid(mp)
        detail["meta_guid"] = mg
        if not mg:
            ok = False
            detail["meta_error"] = "missing/invalid .meta guid"
        mat_rel = A.TARGETS[0 if name == "UI/HeartSaturation" else 1]["material"]
        matp = project / mat_rel
        mat_text = read_text(matp)
        if mat_text is None:
            ok = False
            detail["material_error"] = "missing %s" % mat_rel
        else:
            mm = A.MAT_SHADER_RE.search(mat_text)
            detail["material_m_shader"] = mm.group(0) if mm else None
            if not mm or mm.group(1) != "4800000" or mm.group(2) != mg:
                ok = False
                detail["material_error"] = "material m_Shader does not resolve to this shader's .meta guid/fileID"
            mat_mg = A.meta_guid(project / (mat_rel + ".meta"))
            detail["material_asset_guid"] = mat_mg
            if mat_mg:
                material_guids[name] = mat_mg
        if args.mode == "stub" and state != "stub":
            ok = False
            detail["mode_error"] = "expected stub, got %s" % state
        if args.mode == "applied" and state != "agent35":
            ok = False
            detail["mode_error"] = "expected agent35 body, got %s" % state
        if args.mode == "any" and state not in ("stub", "agent35"):
            ok = False
            detail["mode_error"] = "unexpected body state %s" % state
        add("shader_state[%s]" % name, ok, detail)

    # ---- 2. Properties contract --------------------------------------------
    contract_detail = {}
    contract_ok = True
    for name, _, _ in ASSET_PAIR:
        text = texts.get(name)
        canon = A.canonical_properties(name)
        if text is None:
            contract_ok = False
            contract_detail[name] = "missing"
            continue
        props = A.parse_properties(text)
        names = [p.get("name") for p in props if "name" in p]
        bad_legacy = [p for p in names if p in A.LEGACY_SPRITE_PROPS]
        same = A.props_equal(props, canon)
        contract_detail[name] = {
            "match": same,
            "names": names,
            "count": len(names),
            "forbidden_legacy_declared": bad_legacy,
            "props": props,
        }
        if not same or bad_legacy:
            contract_ok = False
    add("properties_contract", contract_ok, contract_detail)

    # ---- 3. static semantic assertions (when not stub) ----------------------
    def need_all(cid, text, patterns, forbidden=()):
        missing = [p for p in patterns if not re.search(p, text, re.M | re.S)]
        present_forbidden = [p for p in forbidden if re.search(p, text, re.M | re.S)]
        detail = {"missing": missing, "forbidden_present": present_forbidden}
        add(cid, not missing and not present_forbidden, detail)

    heart = strip_comments(texts.get("UI/HeartSaturation", ""))
    if shader_states.get("UI/HeartSaturation") != "stub":
        need_all(
            "heart_semantics", heart,
            [
                r'Shader\s+"UI/HeartSaturation"',
                r'"Queue"\s*=\s*"Transparent"',
                r'"RenderType"\s*=\s*"Transparent"',
                r'"IgnoreProjector"\s*=\s*"True"',
                r'"CanUseSpriteAtlas"\s*=\s*"True"',
                r'Stencil\s*\{[^}]*Ref\s+\[_Stencil\][^}]*Comp\s+\[_StencilComp\][^}]*Pass\s+\[_StencilOp\][^}]*ReadMask\s+\[_StencilReadMask\][^}]*WriteMask\s+\[_StencilWriteMask\]',
                r'Cull\s+Off',
                r'Lighting\s+Off',
                r'ZWrite\s+Off',
                r'ZTest\s+\[unity_GUIZTestMode\]',
                r'Blend\s+One\s+OneMinusSrcAlpha',
                r'ColorMask\s+\[_ColorMask\]',
                r'#include\s+"UnityCG\.cginc"',
                r'#include\s+"UnityUI\.cginc"',
                r'#pragma\s+multi_compile_local\s+_\s+UNITY_UI_CLIP_RECT',
                r'#pragma\s+multi_compile_local\s+_\s+UNITY_UI_ALPHACLIP',
                r'OUT\.color\s*=\s*v\.color\s*\*\s*_Color',
                r'tex2D\(_MainTex,\s*IN\.texcoord\)\s*\+\s*_TextureSampleAdd',
                r'dot\(color\.rgb,\s*half3\(0\.299,\s*0\.587,\s*0\.114\)\)',
                r'lerp\(luma\.xxx,\s*color\.rgb,\s*saturate\(_Saturation\)\)',
                r'UnityGet2DClipping\(IN\.worldPosition\.xy,\s*_ClipRect\)',
                r'clip\(color\.a\s*-\s*0\.001\)',
                r'color\.rgb\s*\*=\s*color\.a;',
                r'Fallback\s+"UI/Default"',
            ],
            forbidden=[r'Blend\s+SrcAlpha', r'Blend\s+DstColor', r'_RendererColor', r'_EnableExternalAlpha'],
        )
    mult = strip_comments(texts.get("UI/Multiply", ""))
    if shader_states.get("UI/Multiply") != "stub":
        need_all(
            "multiply_semantics", mult,
            [
                r'Shader\s+"UI/Multiply"',
                r'"Queue"\s*=\s*"Transparent"',
                r'"RenderType"\s*=\s*"Transparent"',
                r'"IgnoreProjector"\s*=\s*"True"',
                r'"CanUseSpriteAtlas"\s*=\s*"True"',
                r'Stencil\s*\{[^}]*Ref\s+\[_Stencil\][^}]*Comp\s+\[_StencilComp\][^}]*Pass\s+\[_StencilOp\][^}]*ReadMask\s+\[_StencilReadMask\][^}]*WriteMask\s+\[_StencilWriteMask\]',
                r'Cull\s+Off',
                r'Lighting\s+Off',
                r'ZWrite\s+Off',
                r'ZTest\s+\[unity_GUIZTestMode\]',
                r'Blend\s+DstColor\s+Zero',
                r'ColorMask\s+\[_ColorMask\]',
                r'#include\s+"UnityCG\.cginc"',
                r'#include\s+"UnityUI\.cginc"',
                r'#pragma\s+multi_compile_local\s+_\s+UNITY_UI_CLIP_RECT',
                r'OUT\.color\s*=\s*v\.color\s*\*\s*_Color',
                r'tex2D\(_MainTex,\s*IN\.texcoord\)\s*\+\s*_TextureSampleAdd',
                r'UnityGet2DClipping\(IN\.worldPosition\.xy,\s*_ClipRect\)',
                r'lerp\(half4\(1,\s*1,\s*1,\s*1\),\s*color,\s*clipMask\)',
                r'Fallback\s+"UI/Default"',
            ],
            forbidden=[r'color\.rgb\s*\*=\s*color\.a', r'_Saturation', r'Blend\s+One\s+OneMinusSrcAlpha'],
        )
    else:
        add("reconstruction_static_checks", True, {"state": "stub (static semantic checks skipped)"}, status="INFO")

    # ---- 4. material values ------------------------------------------------
    mat_detail = {}
    mat_ok = True
    heart_mat_rel = A.TARGETS[0]["material"]
    mult_mat_rel = A.TARGETS[1]["material"]
    ht = read_text(project / heart_mat_rel) or ""
    mt = read_text(project / mult_mat_rel) or ""
    mat_detail["heart"] = {
        "has_Saturation_0": bool(re.search(r'^\s+_Saturation:\s*0\s*$', ht, re.M)),
        "color_white": approx_color(parse_color(find_field(ht, '_Color')), (1, 1, 1, 1)),
        "ColorMask_15": bool(re.search(r'^\s+_ColorMask:\s*15\s*$', ht, re.M)),
        "StencilComp_8": bool(re.search(r'^\s+_StencilComp:\s*8\s*$', ht, re.M)),
    }
    mat_detail["multiply"] = {
        "color_white": approx_color(parse_color(find_field(mt, '_Color')), (1, 1, 1, 1)),
        "ColorMask_15": bool(re.search(r'^\s+_ColorMask:\s*15\s*$', mt, re.M)),
        "StencilComp_8": bool(re.search(r'^\s+_StencilComp:\s*8\s*$', mt, re.M)),
    }
    if not all(mat_detail["heart"].values()) or not all(mat_detail["multiply"].values()):
        mat_ok = False
    add("material_values", mat_ok, mat_detail)

    # ---- 5. scene usage (GUID-agnostic) ------------------------------------
    scene_detail = {}
    scene_ok = True
    recep = read_text(project / "Assets/Scenes/Reception.unity")
    lobby = read_text(project / "Assets/Scenes/Lobby.unity")
    if recep is None or lobby is None:
        add("scene_usage", True, {"skipped": "Reception.unity or Lobby.unity absent"}, status="SKIP")
    else:
        # HeartObedience_Mat on Reception "Fill" image
        hg = material_guids.get("UI/HeartSaturation")
        rhits = []
        if hg:
            mat_ref = "m_Material: {fileID: 2100000, guid: %s, type: 2}" % hg
            for d in extract_docs(recep):
                if d["class"] == "114" and mat_ref in d["body"]:
                    rhits.append(d)
        hd = {"image_blocks_with_heart_material": len(rhits)}
        if len(rhits) == 1:
            b = rhits[0]["body"]
            hd["image_type"] = find_field(b, 'm_Type')
            hd["color"] = parse_color(find_field(b, 'm_Color'))
            hd["color_white"] = approx_color(hd["color"], (1, 1, 1, 1))
            spr = find_field(b, 'm_Sprite') or ''
            sm = re.search(r'guid: ([0-9a-f]{32})', spr)
            hd["sprite_guid"] = sm.group(1) if sm else None
            hd["sprite_path"] = guids.get(hd["sprite_guid"]) if hd["sprite_guid"] else None
            hd["sprite_exists"] = bool(hd["sprite_path"] and (project / hd["sprite_path"]).is_file())
            hd["filled_type"] = hd["image_type"] == "3"
            hd["fill_method"] = find_field(b, 'm_FillMethod')
            if not (hd["color_white"] and hd["filled_type"] and hd["sprite_exists"]):
                scene_ok = False
        else:
            scene_ok = False
        scene_detail["reception_heart"] = hd

        # MultiplyMaterial on Lobby "night" image
        mg = material_guids.get("UI/Multiply")
        lhits = []
        if mg:
            mat_ref = "m_Material: {fileID: 2100000, guid: %s, type: 2}" % mg
            for d in extract_docs(lobby):
                if d["class"] == "114" and mat_ref in d["body"]:
                    lhits.append(d)
        ld = {"image_blocks_with_multiply_material": len(lhits)}
        if len(lhits) == 1:
            b = lhits[0]["body"]
            go_ref = re.search(r'm_GameObject: \{fileID: (-?\d+)\}', b)
            gofid = go_ref.group(1) if go_ref else None
            goname = None
            go_active = None
            for d in extract_docs(lobby):
                if d["class"] == "1" and d["fid"] == gofid:
                    goname = find_field(d["body"], 'm_Name')
                    go_active = find_field(d["body"], 'm_IsActive')
            rt_size = None
            for d in extract_docs(lobby):
                if d["class"] == "224" and re.search(r'm_GameObject: \{fileID: %s\}' % re.escape(str(gofid)), d["body"]):
                    rt_size = find_field(d["body"], 'm_SizeDelta')
            ld.update({
                "gameobject_fid": gofid,
                "gameobject_name": goname,
                "gameobject_active_at_export": go_active,
                "color": parse_color(find_field(b, 'm_Color')),
                "sprite_ref": find_field(b, 'm_Sprite'),
                "rect_size": rt_size,
            })
            ld["color_is_night_tint"] = approx_color(ld["color"], (0.58431375, 0.627451, 0.7490196, 1.0))
            ld["no_sprite"] = ld["sprite_ref"] == "{fileID: 0}"
            ld["is_night_go"] = goname == "night"
            ld["fullscreen_size"] = bool(rt_size and '1920' in rt_size and '1080' in rt_size)
            if not (ld["color_is_night_tint"] and ld["no_sprite"] and ld["is_night_go"]):
                scene_ok = False
        else:
            scene_ok = False
        scene_detail["lobby_night"] = ld
        add("scene_usage", scene_ok, scene_detail)

    # ---- 6. script usage (only real-script exports carry it; else INFO) -----
    script_evidence = {"saturation_setter": [], "night_setter": []}
    script_dir = project / "Assets/Scripts"
    if script_dir.is_dir():
        for p in script_dir.rglob("*.cs"):
            t = read_text(p)
            if not t or "Cpp2ILHelpers" not in t and len(t) < 2000:
                pass
            if t and 'SetFloat("_Saturation"' in t:
                script_evidence["saturation_setter"].append(str(p.relative_to(project)).replace('\\', '/'))
            if t and re.search(r'night\.SetActive\(', t):
                script_evidence["night_setter"].append(str(p.relative_to(project)).replace('\\', '/'))
    if script_evidence["saturation_setter"] and script_evidence["night_setter"]:
        add("script_usage", True, script_evidence)
    else:
        add("script_usage", True, {
            "found": script_evidence,
            "note": "script usage is only present in a real-script (IL-recovered) export; baseline old dummy export lacks it",
        }, status="INFO")

    failed = [c for c in checks if c["status"] == "FAIL"]
    result = {
        "project": str(project),
        "mode": args.mode,
        "shader_states": shader_states,
        "checks": checks,
        "summary": {
            "PASS": sum(1 for c in checks if c["status"] == "PASS"),
            "FAIL": len(failed),
            "INFO": sum(1 for c in checks if c["status"] == "INFO"),
            "SKIP": sum(1 for c in checks if c["status"] == "SKIP"),
        },
        "ok": not failed,
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=2) + "\n", encoding='utf-8')
    print("agent35 verify_ui_shaders: mode=%s ok=%s %s"
          % (args.mode, result["ok"], result["summary"]))
    for c in checks:
        print("  [%s] %s" % (c["status"], c["id"]))
        if c["status"] == "FAIL":
            print("      detail: %s" % json.dumps(c["detail"])[:400])
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
