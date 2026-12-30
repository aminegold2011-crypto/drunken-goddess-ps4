#!/usr/bin/env python3
"""Apply agent-35 independent reconstructions of UI/HeartSaturation and UI/Multiply.

Text-only, portable across exports (old run 52746669712 and new run 52768422933):
the two shader stub bodies are byte-identical in both exports, while every asset
GUID is re-randomised.  This tool therefore:

  * locates the shader by asset PATH (Assets/Shader/UI_*.shader), never by GUID;
  * verifies the current file is still the DummyShaderTextExporter stub with the
    exact exported Properties contract before replacing it;
  * replaces ONLY the .shader body and leaves the project's existing .meta GUID
    untouched, so material references stay valid in any export;
  * checks <material>.m_Shader guid == <shader>.meta guid and resolves the
    target material by path;
  * is idempotent (second --apply writes 0 files) and all-or-nothing (any
    conflict aborts before writing anything).

Usage:
  python apply_ui_shaders.py --project C:\\taming\\UnityProject --check
  python apply_ui_shaders.py --project C:\\taming\\UnityProject --apply --json-out applied.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

TARGETS = [
    {
        "shader_name": "UI/HeartSaturation",
        "asset": "Assets/Shader/UI_HeartSaturation.shader",
        "source": "UI_HeartSaturation.shader",
        "material": "Assets/Material/HeartObedience_Mat.mat",
        "material_props": ["_Saturation"],
    },
    {
        "shader_name": "UI/Multiply",
        "asset": "Assets/Shader/UI_Multiply.shader",
        "source": "UI_Multiply.shader",
        "material": "Assets/Material/MultiplyMaterial.mat",
        "material_props": [],
    },
]

# Canonical exported Properties contract (taken from the baseline stub body;
# the DummyShaderTextExporter preserves the original Properties block).
CANONICAL_PROPERTIES_TEXT = {
    "UI/HeartSaturation": """
        [PerRendererData] _MainTex ("Sprite Texture", 2D) = "white" {}
        _Color ("Tint", Vector) = (1,1,1,1)
        _Saturation ("Saturation", Range(0, 1)) = 1
        _StencilComp ("Stencil Comparison", Float) = 8
        _Stencil ("Stencil ID", Float) = 0
        _StencilOp ("Stencil Operation", Float) = 0
        _StencilWriteMask ("Stencil Write Mask", Float) = 255
        _StencilReadMask ("Stencil Read Mask", Float) = 255
        _ColorMask ("Color Mask", Float) = 15
    """,
    "UI/Multiply": """
        [PerRendererData] _MainTex ("Sprite Texture", 2D) = "white" {}
        _Color ("Tint", Vector) = (1,1,1,1)
        _StencilComp ("Stencil Comparison", Float) = 8
        _Stencil ("Stencil ID", Float) = 0
        _StencilOp ("Stencil Operation", Float) = 0
        _StencilWriteMask ("Stencil Write Mask", Float) = 255
        _StencilReadMask ("Stencil Read Mask", Float) = 255
        _ColorMask ("Color Mask", Float) = 15
    """,
}

LEGACY_SPRITE_PROPS = ("_RendererColor", "_EnableExternalAlpha", "_ZWrite", "_Flip", "_UseUIAlphaClip")

PROP_LINE_RE = re.compile(
    r'^(?P<attrs>(?:\[[^\]]*\]\s*)*)(?P<name>_[A-Za-z0-9_]+)\s*'
    r'\(\s*"(?P<display>[^"]*)"\s*,\s*(?P<type>[^)]+?)\s*\)\s*=\s*(?P<default>.+?)\s*$'
)
PROP_BLOCK_RE = re.compile(r'\bProperties\s*\{')
META_GUID_RE = re.compile(r'^guid:\s*([0-9a-f]{32})\s*$', re.M)
MAT_SHADER_RE = re.compile(r'm_Shader:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}')


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def extract_properties_block(text: str):
    """Return raw text inside the first top-level Properties { ... } block."""
    m = PROP_BLOCK_RE.search(text)
    if not m:
        return None
    i = m.end() - 1  # at '{'
    depth = 0
    start = i + 1
    while i < len(text):
        ch = text[i]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return text[start:i]
        i += 1
    return None


def _norm_space(s: str) -> str:
    return re.sub(r'\s+', ' ', s.strip())


def parse_properties(text: str):
    """Parse ShaderLab Properties into a list of normalised dicts."""
    block = extract_properties_block(text)
    if block is None:
        return None
    # Split on newlines; declarations are one-per-line in the exported stubs and
    # in our reconstructions.  Also tolerate trailing comments.
    props = []
    for raw_line in block.splitlines():
        line = raw_line.strip()
        if not line or line.startswith('//'):
            continue
        line = re.sub(r'//.*$', '', line).strip()
        if not line:
            continue
        m = PROP_LINE_RE.match(line)
        if not m:
            props.append({"unparsed": line})
            continue
        attrs = [a for a in re.findall(r'\[[^\]]*\]', m.group('attrs'))]
        attrs = [_norm_space(a) for a in attrs]
        ptype = _norm_space(m.group('type'))
        # Normalise "Range(0, 1)" spacing while keeping the token readable.
        ptype = re.sub(r'\(\s*', '(', ptype)
        ptype = re.sub(r'\s*\)', ')', ptype)
        ptype = re.sub(r'\s*,\s*', ', ', ptype)
        props.append({
            "attrs": attrs,
            "name": m.group('name'),
            "display": m.group('display'),
            "type": ptype,
            "default": _norm_space(m.group('default')),
        })
    return props


def canonical_properties(shader_name: str):
    return parse_properties("Properties {" + CANONICAL_PROPERTIES_TEXT[shader_name] + "}")


def props_equal(a, b) -> bool:
    return a is not None and b is not None and a == b


def is_dummy_stub(text: str) -> bool:
    return "//DummyShaderTextExporter" in text


def find_top_level_shader_name(text: str):
    m = re.search(r'^\s*Shader\s+"([^"]+)"', text, re.M)
    return m.group(1) if m else None


def meta_guid(meta_path: Path):
    if not meta_path.is_file():
        return None
    m = META_GUID_RE.search(meta_path.read_text(encoding='utf-8', errors='replace'))
    return m.group(1) if m else None


def evaluate(project: Path, source_dir: Path):
    """Preflight all targets.  Returns (records, ok)."""
    project = project.resolve()
    source_dir = source_dir.resolve()
    records = []
    ok = True
    for t in TARGETS:
        name = t["shader_name"]
        rec = {
            "shader": name,
            "asset": t["asset"],
            "material": t["material"],
            "status": None,
            "action": None,
            "reasons": [],
        }
        records.append(rec)

        shader_path = project / t["asset"]
        meta_path = project / (t["asset"] + ".meta")
        mat_path = project / t["material"]
        src_path = source_dir / t["source"]

        if not src_path.is_file():
            rec["status"] = "conflict"
            rec["reasons"].append("missing deliverable source: %s" % src_path.name)
            ok = False
            continue
        src_bytes = src_path.read_bytes()
        src_text = src_bytes.decode('utf-8')
        rec["source_sha256"] = sha256_bytes(src_bytes)
        rec["source_bytes"] = len(src_bytes)

        # Deliverable self-checks: name + Properties contract + non-stub.
        src_name = find_top_level_shader_name(src_text)
        if src_name != name:
            rec["status"] = "conflict"
            rec["reasons"].append("deliverable shader name %r != %r" % (src_name, name))
            ok = False
            continue
        if is_dummy_stub(src_text):
            rec["status"] = "conflict"
            rec["reasons"].append("deliverable still contains DummyShaderTextExporter marker")
            ok = False
            continue
        src_props = parse_properties(src_text)
        canon = canonical_properties(name)
        if not props_equal(src_props, canon):
            rec["status"] = "conflict"
            rec["reasons"].append("deliverable Properties block does not match exported contract")
            ok = False
            continue
        declared = {p.get("name") for p in src_props}
        for bad in LEGACY_SPRITE_PROPS:
            if bad in declared:
                rec["status"] = "conflict"
                rec["reasons"].append("deliverable declares forbidden legacy property %s" % bad)
                ok = False

        if not shader_path.is_file():
            rec["status"] = "conflict"
            rec["reasons"].append("target shader missing: %s" % t["asset"])
            ok = False
            continue
        cur_bytes = shader_path.read_bytes()
        cur_text = cur_bytes.decode('utf-8', errors='replace')
        rec["preimage_sha256"] = sha256_bytes(cur_bytes)
        rec["preimage_bytes"] = len(cur_bytes)

        # .meta + material wiring checks (GUID-agnostic, resolved per target).
        mguid = meta_guid(meta_path)
        rec["meta_guid"] = mguid
        if not mguid:
            rec["status"] = "conflict"
            rec["reasons"].append("missing or invalid shader .meta guid")
            ok = False
        if not mat_path.is_file():
            rec["status"] = "conflict"
            rec["reasons"].append("material missing: %s" % t["material"])
            ok = False
        elif mguid:
            mat_text = mat_path.read_text(encoding='utf-8', errors='replace')
            mm = MAT_SHADER_RE.search(mat_text)
            rec["material_shader_ref"] = mm.group(0) if mm else None
            if not mm:
                rec["status"] = "conflict"
                rec["reasons"].append("material has no m_Shader reference")
                ok = False
            elif mm.group(1) != "4800000":
                rec["status"] = "conflict"
                rec["reasons"].append("material m_Shader fileID %s != 4800000" % mm.group(1))
                ok = False
            elif mm.group(2) != mguid:
                rec["status"] = "conflict"
                rec["reasons"].append(
                    "material m_Shader guid %s != shader .meta guid %s" % (mm.group(2), mguid))
                ok = False
            for prop in t["material_props"]:
                if not re.search(r'^\s+%s:\s' % re.escape(prop), mat_text, re.M):
                    rec["status"] = "conflict"
                    rec["reasons"].append("material missing expected property %s" % prop)
                    ok = False

        # State of the target file.
        if rec["status"] == "conflict":
            continue
        if sha256_bytes(cur_bytes) == rec["source_sha256"]:
            rec["status"] = "already_applied"
            rec["action"] = "none"
            continue
        if not is_dummy_stub(cur_text):
            rec["status"] = "conflict"
            rec["reasons"].append("target is not a DummyShaderTextExporter stub (unexpected preimage)")
            ok = False
            continue
        if find_top_level_shader_name(cur_text) != name:
            rec["status"] = "conflict"
            rec["reasons"].append("target shader name %r != %r" % (find_top_level_shader_name(cur_text), name))
            ok = False
            continue
        if not props_equal(parse_properties(cur_text), canon):
            rec["status"] = "conflict"
            rec["reasons"].append("target stub Properties block differs from the exported contract")
            ok = False
            continue
        rec["status"] = "stub"
        rec["action"] = "replace_body"
    return records, ok


def run(project: Path, source_dir: Path, apply: bool):
    records, ok = evaluate(project, source_dir)
    result = {
        "mode": "apply" if apply else "check",
        "project": str(project),
        "source_dir": str(source_dir),
        "ok": ok,
        "targets": records,
    }
    if not ok or not apply:
        result["written"] = 0
        result["unchanged"] = sum(1 for r in records if r["status"] == "already_applied")
        return result
    written = 0
    for t, rec in zip(TARGETS, records):
        if rec["status"] != "stub":
            continue
        src_bytes = (source_dir / t["source"]).read_bytes()
        dst = project / t["asset"]
        dst.write_bytes(src_bytes)
        written += 1
    # Re-evaluate after writing to verify the applied state and idempotence.
    after, ok_after = evaluate(project, source_dir)
    result["targets"] = after
    result["written"] = written
    result["unchanged"] = sum(1 for r in after if r["status"] == "already_applied")
    result["ok"] = ok_after and all(r["status"] == "already_applied" for r in after)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True, help="Unity project root (contains Assets/)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="plan only (default)")
    mode.add_argument("--apply", action="store_true", help="write shader bodies after preflight")
    ap.add_argument("--source-dir", default=str(HERE), help="directory holding the two .shader files")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    project = Path(args.project)
    source_dir = Path(args.source_dir)
    apply = bool(args.apply)
    result = run(project, source_dir, apply)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=2) + "\n", encoding='utf-8')
    print("agent35 apply_ui_shaders: mode=%s ok=%s written=%d unchanged=%d"
          % (result["mode"], result["ok"], result["written"], result["unchanged"]))
    for r in result["targets"]:
        print("  %-20s status=%-15s preimage=%s source=%s"
              % (r["shader"], r["status"], (r.get("preimage_sha256") or "-")[:16],
                 (r.get("source_sha256") or "-")[:16]))
        for reason in r.get("reasons", []):
            print("    CONFLICT: %s" % reason)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
