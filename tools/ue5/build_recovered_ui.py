#!/usr/bin/env python3
"""Task p53: deterministic post-processor for recovered cooked UI/UMG data.

Subcommands
-----------
  summarize-kismet --state-probe <sp_all_ui.json> --out analysis/ui/blueprint_evidence.json
      Parse the raw Kismet bytecode expression dump produced by
      tools/gameplay/state_probe for the 101 widget Blueprint packages and emit
      a compact, reviewable evidence manifest (timers, latent delays,
      visibility/enable/text/brush calls, animation calls, delegate binds,
      text constants, object constants).

  build --repo-root <repo> [--out-trees ...] [--out-assets ...]
      Join the committed e06 layout extraction (analysis/ui/layouts/**),
      b06 widget inventory, blueprint evidence, package hashes and
      localization tables into:
        analysis/ui/recovered_widget_trees.json
        analysis/ui/widget_assets_map.json

  check --repo-root <repo>
      Validate both outputs against the committed JSON Schemas, verify
      embedded SHA-256 hashes against the hash manifest, verify all asset
      references resolve, verify all localization keys resolve, and verify
      required shipped screens are covered.

Only derived metadata is written. No original game bytes are emitted.
"""
from __future__ import annotations

import argparse
import collections
import copy
import glob
import hashlib
import json
import os
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

TOOL = "tools/ue5/build_recovered_ui.py"
VERSION = "1.0"
TREES_SCHEMA = "dgps4.recovered_widget_trees/1"
ASSETS_SCHEMA = "dgps4.widget_assets_map/1"
EVIDENCE_SCHEMA = "dgps4.blueprint_evidence/1"
HASHES_SCHEMA = "dgps4.ui_asset_hashes/1"

# Enum values verified from the usmap mappings generated from the shipping exe
# (C:\Users\RDP\AppData\Local\Temp\dgps4_b06_ui_probe.usmap, sha256 d43af4f5...).
ENUMS = {
    "ESlateVisibility": {
        "0": "Visible",
        "1": "Collapsed",
        "2": "Hidden",
        "3": "HitTestInvisible",
        "4": "SelfHitTestInvisible",
        "5": "MAX",
    },
    "EHorizontalAlignment": {"0": "Fill", "1": "Left", "2": "Center", "3": "Right"},
    "EVerticalAlignment": {"0": "Fill", "1": "Top", "2": "Center", "3": "Bottom"},
    "ESlateSizeRule": {"0": "Automatic", "1": "Fill"},
}
VISIBILITY_BY_NAME = {v: int(k) for k, v in ENUMS["ESlateVisibility"].items()}

SCRIPT_MODULE_HINTS = {
    "UMG": "Engine UMG runtime (/Script/UMG, in shipping executable)",
    "Engine": "Engine core/runtime (/Script/Engine, in shipping executable)",
    "Bacchus": "Game module native UI/data classes (/Script/Bacchus, in shipping executable)",
    "UINavigation": "UINavigation plugin (/Script/UINavigation, plugin runtime)",
    "NiagaraUIRenderer": "NiagaraUIRenderer plugin (/Script/NiagaraUIRenderer, plugin runtime)",
    "CommonUI": "CommonUI plugin (/Script/CommonUI, plugin runtime)",
    "Slate": "Slate UI module (/Script/Slate, engine)",
    "SlateCore": "SlateCore module (/Script/SlateCore, engine)",
    "LowEntryExtendedStandardLibrary": "LowEntryExtendedStandardLibrary plugin (/Script/LowEntryExtendedStandardLibrary)",
}


# ---------------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(doc, ensure_ascii=False, indent=1)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def normalize_package(path: str):
    """Normalize an object path such as /Game/X/Y.Z_C:Sub to package /Game/X/Y."""
    if not isinstance(path, str):
        return None
    p = path.strip().strip("'")
    if not p.startswith("/"):
        return None
    # Strip a .uasset suffix if present.
    if p.endswith(".uasset"):
        p = p[:-7]
    slash = p.rfind("/")
    dot = p.find(".", slash)
    if dot >= 0:
        p = p[:dot]
    p = p.rstrip("/")
    return p or None


def package_basename(package: str) -> str:
    return package.rsplit("/", 1)[-1]


def is_script_path(path: str) -> bool:
    return isinstance(path, str) and path.startswith("/Script/")


def script_module_from_path(path: str):
    if not is_script_path(path):
        return None
    rest = path[len("/Script/"):]
    return rest.split(".", 1)[0].split("/", 1)[0]


def unescape_quoted(raw: str) -> str:
    """Decode backslash escapes inside a raw expression string literal body."""
    try:
        return json.loads('"' + raw + '"')
    except Exception:
        out = []
        i = 0
        while i < len(raw):
            c = raw[i]
            if c == "\\" and i + 1 < len(raw):
                n = raw[i + 1]
                mapping = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\", "'": "'"}
                if n in mapping:
                    out.append(mapping[n])
                    i += 2
                    continue
                if n == "u" and i + 5 < len(raw) and all(ch in "0123456789abcdefABCDEF" for ch in raw[i + 2:i + 6]):
                    out.append(chr(int(raw[i + 2:i + 6], 16)))
                    i += 6
                    continue
                out.append(n)
                i += 2
                continue
            out.append(c)
            i += 1
        return "".join(out)


# ---------------------------------------------------------------------------
# Kismet bytecode expression parser (format emitted by tools/gameplay/state_probe)
# ---------------------------------------------------------------------------

def find_matching(s: str, start: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    i = start
    n = len(s)
    in_str = False
    esc = False
    while i < n:
        c = s[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == open_ch:
                depth += 1
            elif c == close_ch:
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return -1


def split_top_level(s: str, sep: str = ",") -> list:
    parts = []
    start = 0
    depth = 0
    in_str = False
    esc = False
    pairs = {"(": ")", "[": "]", "{": "}"}
    closers = set(pairs.values())
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c in pairs:
                depth += 1
            elif c in closers:
                depth -= 1
            elif c == sep and depth == 0:
                parts.append(s[start:i])
                start = i + 1
        i += 1
    parts.append(s[start:])
    return parts


def _read_quoted_value(s: str, i: int):
    """s[i] == '"'; return (decoded_string, next_index_after_quote)."""
    j = i + 1
    esc = False
    buf = []
    n = len(s)
    while j < n:
        c = s[j]
        if esc:
            buf.append("\\")
            buf.append(c)
            esc = False
        elif c == "\\":
            esc = True
        elif c == '"':
            return unescape_quoted("".join(buf)), j + 1
        else:
            buf.append(c)
        j += 1
    return unescape_quoted("".join(buf)), n


def _iter_fields(inner: str) -> dict:
    fields = {}
    i = 0
    n = len(inner)
    while i < n:
        while i < n and inner[i] in " \t\r\n":
            i += 1
        if i >= n:
            break
        km = re.match(r"([A-Za-z_]\w*)=", inner[i:])
        if not km:
            nxt = re.search(r"\s+(?=[A-Za-z_]\w*=)", inner[i:])
            if not nxt:
                break
            i += nxt.end()
            continue
        key = km.group(1)
        i += km.end()
        if i < n and inner.startswith("EX_", i):
            val, i2 = parse_expr_at(inner, i)
            fields[key] = val
            i = i2 if i2 > i else i + 1
        elif i < n and inner[i] == "[":
            close = find_matching(inner, i, "[", "]")
            if close == -1:
                close = n
            content = inner[i + 1:close]
            items = []
            if content.strip():
                for part in split_top_level(content):
                    p = part.strip()
                    if not p:
                        continue
                    if p.startswith("EX_"):
                        v, _ = parse_expr_at(p, 0)
                        items.append(v)
                    else:
                        items.append({"_raw": p})
            fields[key] = items
            i = close + 1
        elif i < n and inner[i] == "{":
            close = find_matching(inner, i, "{", "}")
            if close == -1:
                close = n
            fields[key] = {"_braces": inner[i + 1:close]}
            i = close + 1
        elif i < n and inner[i] == '"':
            val, i2 = _read_quoted_value(inner, i)
            fields[key] = val
            i = i2
        else:
            rest = inner[i:]
            m = re.search(r"\s+(?=[A-Za-z_]\w*=)", rest)
            if m:
                fields[key] = rest[:m.start()].strip()
                i += m.end()
            else:
                fields[key] = rest.strip()
                i = n
    return fields


_CONST_KINDS = {
    "IntConst", "FloatConst", "DoubleConst", "ByteConst", "Int64Const",
    "StringConst", "UnicodeStringConst", "NameConst", "SkipOffsetConst",
}


def _parse_text_const_inner(inner: str) -> dict:
    m = re.search(r"Value\s*=\s*\{", inner)
    braces = ""
    if m:
        open_i = inner.index("{", m.start())
        close = find_matching(inner, open_i, "{", "}")
        braces = inner[open_i + 1:close] if close != -1 else inner[open_i + 1:]

    def str_field(field: str):
        mm = re.search(field + r"\s*:\s*EX_StringConst\(Value=\"", braces)
        if not mm:
            return None
        return _read_quoted_value(braces, mm.end() - 1)[0]

    lit_type = None
    lt = re.search(r"TextLiteralType\s*:\s*\{[^{}]*?value__\s*:\s*(\d+)", braces)
    if lt:
        lit_type = int(lt.group(1))
    return {
        "key": str_field("KeyString"),
        "table": str_field("TableIdString"),
        "namespace": str_field("Namespace"),
        "source_string": str_field("SourceString"),
        "literal_type": lit_type,
    }


def parse_call_inner(name: str, inner: str) -> dict:
    kind = "EX_" + name
    simple = {"kind": kind}
    if name in ("InstanceVariable", "LocalVariable"):
        m = re.search(r"Path:\[([^\]]*)\]", inner)
        path = m.group(1) if m else None
        owner_m = re.search(r"ResolvedOwner:([A-Za-z_]\w*)'([^']*)'", inner)
        simple["path"] = path
        if owner_m:
            simple["owner_type"] = owner_m.group(1)
            simple["owner_path"] = owner_m.group(2)
        else:
            owner_m = re.search(r"ResolvedOwner:([A-Za-z_]\w*)", inner)
            if owner_m:
                simple["owner_type"] = owner_m.group(1)
        return simple
    if name == "ObjectConst":
        m = re.search(r"Value=([A-Za-z_]\w*)'([^']*)'", inner)
        if m:
            simple["object_class"] = m.group(1)
            simple["path"] = m.group(2)
        else:
            simple["raw_inner"] = inner[:400]
        return simple
    if name in _CONST_KINDS:
        if name in ("StringConst", "UnicodeStringConst"):
            m = re.search(r"Value=\"", inner)
            if m:
                val, _ = _read_quoted_value(inner, m.end() - 1)
                simple["value"] = val
                return simple
            m = re.search(r"Value=(.*)$", inner)
            simple["value"] = m.group(1) if m else inner
            return simple
        m = re.search(r"Value=(.*)$", inner)
        raw = m.group(1).strip() if m else ""
        simple["value_raw"] = raw
        try:
            if name in ("FloatConst", "DoubleConst"):
                simple["value"] = float(raw)
            elif name in ("IntConst", "ByteConst", "Int64Const", "SkipOffsetConst"):
                simple["value"] = int(raw.split()[0])
            else:
                simple["value"] = raw
        except Exception:
            simple["value"] = raw
        return simple
    if name == "TextConst":
        simple["text"] = _parse_text_const_inner(inner)
        return simple
    if name == "SoftObjectConst":
        m = re.search(r"Value\s*=\s*EX_StringConst\(Value=\"", inner)
        if m:
            simple["path"] = _read_quoted_value(inner, m.end() - 1)[0]
        else:
            m2 = re.search(r"EX_ObjectConst\(Value=[A-Za-z_]\w*'([^']*)'", inner)
            if m2:
                simple["path"] = m2.group(1)
            else:
                simple["raw_inner"] = inner[:400]
        return simple
    if name in ("True", "False", "Self", "NoObject", "Null"):
        return simple
    # generic EX_ call / struct with Key=Value fields
    fields = _iter_fields(inner)
    simple.update(fields)
    return simple


def parse_expr_at(s: str, i: int):
    m = re.match(r"EX_(\w+)", s[i:])
    if not m:
        end = i
        while end < len(s) and s[end] not in " ,)]}":
            end += 1
        return {"kind": "raw", "raw": s[i:end], "_raw": s[i:end]}, max(end, i + 1)
    name = m.group(1)
    j = i + m.end()
    if j < len(s) and s[j] == "<":
        k = s.find(">", j)
        if k != -1:
            j = k + 1
    offset = None
    m2 = re.match(r"@(\d+)", s[j:])
    if m2:
        offset = int(m2.group(1))
        j += m2.end()
    if j < len(s) and s[j] == "(":
        close = find_matching(s, j, "(", ")")
        if close == -1:
            inner = s[j + 1:]
            end = len(s)
        else:
            inner = s[j + 1:close]
            end = close + 1
        expr = parse_call_inner(name, inner)
        expr["_offset"] = offset
        expr["_raw"] = s[i:end]
        return expr, end
    k = j
    while k < len(s) and s[k] not in " ,)]}\n":
        k += 1
    return {"kind": "EX_" + name, "raw": s[i:k], "_offset": offset, "_raw": s[i:k]}, max(k, i + 1)


def parse_expr_line(line: str) -> dict:
    """Parse a top-level Kismet line.

    Statement expressions such as EX_Let<EX_Let>@1392 Assignment=... or
    EX_Context<EX_Context>@15 ContextExpression=... are printed without an
    enclosing parenthesis pair, while call expressions such as
    EX_CallMath(Parameters=[...] StackNode=...) use parentheses.  Both forms
    are handled here.
    """
    s = line.strip()
    if not s:
        return {"kind": "empty"}
    m = re.match(r"EX_(\w+)", s)
    if not m:
        return {"kind": "raw", "raw": s[:400], "_raw": s}
    name = m.group(1)
    j = m.end()
    if j < len(s) and s[j] == "<":
        k = s.find(">", j)
        if k != -1:
            j = k + 1
    offset = None
    m2 = re.match(r"@(\d+)", s[j:])
    if m2:
        offset = int(m2.group(1))
        j += m2.end()
    if j < len(s) and s[j] == "(":
        expr, _ = parse_expr_at(s, 0)
        return expr
    rest = s[j:].lstrip()
    fields = _iter_fields(rest)
    expr = {"kind": "EX_" + name, "raw": s, "_offset": offset, "_raw": s}
    expr.update(fields)
    return expr


def parse_stack_node(token) -> dict:
    """Parse StackNode token: Class'/Script/UMG.UserWidget:PlayAnimation' or Function'/...'."""
    if not isinstance(token, str):
        return {"raw": None, "target": None}
    m = re.search(r"([A-Za-z_]+)'([^']*)'", token)
    if not m:
        return {"raw": token, "target": token}
    node_type, path = m.group(1), m.group(2)
    result = {"raw": token, "node_type": node_type, "path": path}
    if path.startswith("/Script/") and ":" in path:
        mod_class, func = path.rsplit(":", 1)
        rest = mod_class[len("/Script/"):]
        if "." in rest:
            module, cls = rest.split(".", 1)
        else:
            module, cls = rest, ""
        result.update({"module": module, "class": cls, "function": func,
                       "target": f"{module}.{cls}:{func}" if cls else f"{module}:{func}"})
    elif ":" in path:
        pkg, func = path.rsplit(":", 1)
        result.update({"module": None, "class": None, "function": func,
                       "target": f"Function:{func}", "owner_package": pkg})
    return result


def call_name(expr: dict):
    """Return parsed call identity for a call expression."""
    if not isinstance(expr, dict):
        return None
    kind = expr.get("kind", "")
    if kind not in ("EX_FinalFunction", "EX_CallMath", "EX_LocalFinalFunction",
                    "EX_VirtualFunction", "EX_LocalVirtualFunction", "EX_LocalVirtualFunction"):
        return None
    if "StackNode" in expr:
        return parse_stack_node(expr.get("StackNode"))
    if "VirtualFunctionName" in expr:
        fn = expr.get("VirtualFunctionName")
        return {"raw": f"virtual:{fn}", "node_type": "Virtual", "path": None, "target": f"virtual:{fn}",
                "module": None, "class": None, "function": fn}
    return None


def args_of(expr: dict) -> list:
    val = expr.get("Parameters")
    if isinstance(val, list):
        return val
    return []


def describe_target(expr) -> dict:
    if expr is None:
        return {"kind": "implicit_self", "name": "self"}
    if not isinstance(expr, dict):
        return {"kind": "unknown", "name": None}
    k = expr.get("kind")
    if k in ("EX_InstanceVariable", "EX_LocalVariable"):
        return {
            "kind": "instance_variable" if k == "EX_InstanceVariable" else "local_variable",
            "name": expr.get("path"),
            "owner_type": expr.get("owner_type"),
            "owner_path": expr.get("owner_path"),
        }
    if k == "EX_Self":
        return {"kind": "self", "name": "self"}
    if k == "EX_Context":
        obj = expr.get("ObjectExpression")
        return {"kind": "context", "name": None, "object": describe_target(obj)}
    return {"kind": k or "unknown", "name": None}


def describe_value(expr) -> dict:
    """Compact JSON-friendly summary of an expression used as an argument/value."""
    if not isinstance(expr, dict):
        return {"kind": "none"}
    k = expr.get("kind", "")
    if k in ("EX_InstanceVariable", "EX_LocalVariable"):
        return {"kind": "instance_variable" if k == "EX_InstanceVariable" else "local_variable",
                "name": expr.get("path"), "owner_type": expr.get("owner_type")}
    if k == "EX_Self":
        return {"kind": "self"}
    if k in ("EX_IntConst", "EX_FloatConst", "EX_DoubleConst", "EX_ByteConst", "EX_Int64Const"):
        return {"kind": "const", "type": k[3:], "value": expr.get("value")}
    if k in ("EX_StringConst", "EX_UnicodeStringConst"):
        return {"kind": "const", "type": k[3:], "value": expr.get("value")}
    if k in ("EX_True", "EX_False"):
        return {"kind": "const", "type": "Bool", "value": k == "EX_True"}
    if k == "EX_NameConst":
        return {"kind": "const", "type": "Name", "value": expr.get("value")}
    if k == "EX_SkipOffsetConst":
        return {"kind": "const", "type": "SkipOffset", "value": expr.get("value")}
    if k == "EX_ObjectConst":
        return {"kind": "object_const", "object_class": expr.get("object_class"),
                "path": expr.get("path"), "package": normalize_package(expr.get("path"))}
    if k == "EX_SoftObjectConst":
        return {"kind": "soft_object_const", "path": expr.get("path"),
                "package": normalize_package(expr.get("path"))}
    if k == "EX_NoObject":
        return {"kind": "no_object"}
    if k == "EX_TextConst":
        return {"kind": "text_const", **expr.get("text", {})}
    if k == "EX_StructConst":
        return {"kind": "struct_const", "struct": parse_stack_node(expr.get("Struct"))}
    cn = call_name(expr)
    if cn:
        args = [describe_value(a) for a in args_of(expr)]
        return {"kind": "call", "call": cn.get("target"), "args": args}
    raw = expr.get("_raw")
    return {"kind": k or "raw", "raw": (raw or "")[:400]}


def walk_expr(expr, callback, parent=None, field=None):
    """Depth-first walk over parsed expression dictionaries."""
    if isinstance(expr, list):
        for item in expr:
            walk_expr(item, callback, parent, field)
        return
    if not isinstance(expr, dict):
        return
    if "kind" in expr and str(expr["kind"]).startswith("EX_"):
        callback(expr, parent, field)
    for key, val in list(expr.items()):
        if key in ("_raw", "_offset") or key == "kind":
            continue
        if key == "StackNode":
            continue
        if isinstance(val, (dict, list)):
            walk_expr(val, callback, expr, key)


def _extract_latent_info(args: list) -> dict:
    info = {}
    for a in args:
        if isinstance(a, dict) and a.get("kind") == "EX_StructConst":
            props = a.get("Properties") or []
            for p in props:
                if not isinstance(p, dict):
                    continue
                pk = p.get("kind")
                if pk == "EX_SkipOffsetConst":
                    info["skip_offset"] = p.get("value")
                elif pk == "EX_IntConst":
                    info["uuid"] = p.get("value")
                elif pk == "EX_NameConst":
                    info["function_name"] = p.get("value")
    return info


def analyze_function(package: str, fn_name: str, export_index: int, lines: list,
                     package_acc: dict) -> dict:
    """Parse the Kismet lines of one function and accumulate evidence."""
    parsed = []  # (line_index, line, expr)
    binds = []    # (line_index, delegate_local, function_name, self_term)
    bind_counter = 0

    for idx, line in enumerate(lines):
        e = parse_expr_line(line)
        parsed.append((idx, line, e))
        # collect binds first so timers can resolve delegate variables in order
        def cb(expr, parent=None, field=None):
            nonlocal bind_counter
            if expr.get("kind") == "EX_BindDelegate":
                delegate = describe_target(expr.get("Delegate"))
                fn = expr.get("FunctionName")
                bind = {
                    "function": fn_name,
                    "line_index": idx,
                    "offset": expr.get("_offset"),
                    "delegate": delegate,
                    "function_name": fn,
                    "object_term": describe_target(expr.get("ObjectTerm")),
                }
                package_acc["delegate_binds"].append(bind)
                binds.append((idx, delegate.get("name"), fn))
                bind_counter += 1
        walk_expr(e, cb)

    def resolve_callback(delegate_name, line_idx):
        if not delegate_name:
            return None
        best = None
        for b_idx, b_name, b_fn in binds:
            if b_name == delegate_name and b_idx <= line_idx:
                if best is None or b_idx >= best[0]:
                    best = (b_idx, b_fn)
        if best:
            return best[1]
        for b_idx, b_name, b_fn in binds:
            if b_name == delegate_name:
                return b_fn
        return None

    # Call site collection
    local_timers = []
    local_function_info = {"name": fn_name, "export_index": export_index, "kismet_lines": len(lines)}

    def handle_call(expr, target_expr, line_idx, parent_kind):
        cn = call_name(expr)
        if not cn:
            return
        func = cn.get("function")
        target = describe_target(target_expr)
        args = args_of(expr)
        arg_desc = [describe_value(a) for a in args]
        offset = expr.get("_offset")
        line_idx_now = line_idx
        package_acc["call_counts"][cn.get("target") or "unknown"] += 1

        # visibility / enable / text / brush bindings (virtual or stacknode context calls)
        if func == "SetVisibility":
            value = arg_desc[0] if arg_desc else {"kind": "none"}
            enum_val = value.get("value") if value.get("kind") == "const" else None
            enum_name = ENUMS["ESlateVisibility"].get(str(enum_val)) if enum_val is not None else None
            package_acc["visibility"].append({
                "function": fn_name, "line_index": line_idx_now, "offset": offset,
                "call": cn.get("target"), "target": target, "value": value,
                "visibility_byte": enum_val, "visibility_name": enum_name,
                "raw_line": expr.get("_raw", "")[:600],
            })
        elif func == "SetIsEnabled":
            package_acc["enable"].append({
                "function": fn_name, "line_index": line_idx_now, "offset": offset,
                "call": cn.get("target"), "target": target,
                "value": arg_desc[0] if arg_desc else {"kind": "none"},
                "raw_line": expr.get("_raw", "")[:600],
            })
        elif func == "SetText":
            package_acc["text_sets"].append({
                "function": fn_name, "line_index": line_idx_now, "offset": offset,
                "call": cn.get("target"), "target": target,
                "value": arg_desc[0] if arg_desc else {"kind": "none"},
                "raw_line": expr.get("_raw", "")[:700],
            })
        elif func and func.startswith("SetBrush"):
            package_acc["brush_sets"].append({
                "function": fn_name, "line_index": line_idx_now, "offset": offset,
                "call": cn.get("target"), "target": target, "args": arg_desc,
                "raw_line": expr.get("_raw", "")[:700],
            })
        elif func in ("SetColorAndOpacity", "SetRenderOpacity", "SetFont", "SetToolTipText"):
            package_acc["style_calls"].append({
                "function": fn_name, "line_index": line_idx_now, "offset": offset,
                "call": cn.get("target"), "target": target, "args": arg_desc,
            })
        elif func in ("SetTextPropertyByName", "SetIntPropertyByName", "SetObjectPropertyByName",
                      "SetBoolPropertyByName", "SetFloatPropertyByName", "SetVector2DPropertyByName",
                      "SetColorPropertyByName", "SetNamePropertyByName"):
            package_acc["property_sets"].append({
                "function": fn_name, "line_index": line_idx_now, "offset": offset,
                "call": cn.get("target"), "args": arg_desc,
            })
        elif func in ("PlayAnimation", "PlayAnimationForward", "PlayAnimationReverse",
                      "StopAnimation", "SetPlaybackSpeed", "SetAnimationCurrentTime",
                      "IsAnimationPlaying", "NewPlayAnimationProxyObject"):
            package_acc["animation_calls"].append({
                "function": fn_name, "line_index": line_idx_now, "offset": offset,
                "call": cn.get("target"), "target": target, "args": arg_desc,
                "raw_line": expr.get("_raw", "")[:800],
            })
        elif func == "K2_SetTimerDelegate":
            site = {
                "function": fn_name, "line_index": line_idx_now, "offset": offset,
                "call": cn.get("target"), "args": arg_desc,
                "raw_line": expr.get("_raw", "")[:1000],
            }
            # Delegate, Time, bLooping, bMaxOncePerFrame, InitialStartDelay, InitialStartDelayVariance
            if len(args) >= 1:
                a0 = args[0]
                if isinstance(a0, dict) and a0.get("kind") in ("EX_LocalVariable", "EX_InstanceVariable"):
                    dname = a0.get("path")
                    site["delegate_variable"] = dname
                    site["callback_function"] = resolve_callback(dname, line_idx_now)
            vals = []
            for a in args:
                if isinstance(a, dict):
                    vals.append(describe_value(a))
                else:
                    vals.append({"kind": "raw"})
            if len(vals) >= 2:
                site["time"] = vals[1]
                if vals[1].get("kind") == "const":
                    site["time_seconds"] = vals[1].get("value")
            if len(vals) >= 3:
                site["looping"] = vals[2].get("value") if vals[2].get("kind") == "const" else vals[2]
            if len(vals) >= 4:
                site["max_once_per_frame"] = vals[3].get("value") if vals[3].get("kind") == "const" else vals[3]
            if len(vals) >= 5:
                site["initial_start_delay"] = vals[4]
            if len(vals) >= 6:
                site["initial_start_delay_variance"] = vals[5]
            site["parameter_labels_hypothesis"] = [
                "Delegate", "Time", "bLooping", "bMaxOncePerFrame",
                "InitialStartDelay", "InitialStartDelayVariance",
            ]
            site["parameter_labels_confidence"] = "hypothesis (K2_SetTimerDelegate positional args)"
            package_acc["timers"].append(site)
            local_timers.append(site)
        elif func in ("K2_ClearAndInvalidateTimerHandle", "K2_IsValidTimerHandle"):
            handle = arg_desc[1] if len(arg_desc) > 1 else (arg_desc[0] if arg_desc else {"kind": "none"})
            package_acc["timer_handle_ops"].append({
                "function": fn_name, "line_index": line_idx_now, "offset": offset,
                "call": func, "handle": handle,
                "raw_line": expr.get("_raw", "")[:500],
            })
        elif func in ("Delay", "DelayUntilNextTick", "DelayFrames"):
            rec = {
                "function": fn_name, "line_index": line_idx_now, "offset": offset,
                "call": cn.get("target"), "func": func, "args": arg_desc,
                "latent_action": _extract_latent_info(args),
                "raw_line": expr.get("_raw", "")[:700],
            }
            if func == "Delay" and len(args) >= 2:
                d = describe_value(args[1])
                rec["duration"] = d
                if d.get("kind") == "const" and isinstance(d.get("value"), (int, float)):
                    rec["duration_seconds"] = float(d["value"])
            if func == "DelayFrames" and len(args) >= 2:
                f = describe_value(args[1])
                rec["frames"] = f
                if f.get("kind") == "const":
                    rec["frames_value"] = f.get("value")
            package_acc["delays"].append(rec)

    # Walk each parsed line; handle EX_Context calls and direct calls once
    for idx, line, e in parsed:
        handled_ids = set()

        def cb(expr, parent=None, field=None):
            kind = expr.get("kind")
            if kind == "EX_Context":
                call = expr.get("ContextExpression")
                target = expr.get("ObjectExpression")
                if isinstance(call, dict):
                    handle_call(call, target, idx, kind)
                    handled_ids.add(id(call))
                return
            cn = call_name(expr)
            if cn:
                if id(expr) in handled_ids:
                    return
                # Direct calls: PlayAnimation*, timer, delay, proxy, library calls.
                # Context virtual calls are already handled by their EX_Context parent.
                if parent is not None and parent.get("kind") == "EX_Context" and field == "ContextExpression":
                    return
                handle_call(expr, None, idx, parent.get("kind") if isinstance(parent, dict) else None)
            elif kind == "EX_TextConst":
                package_acc["text_consts"].append({
                    "function": fn_name, "line_index": idx, "offset": expr.get("_offset"),
                    **expr.get("text", {}),
                })
            elif kind == "EX_ObjectConst":
                package_acc["_object_const_hits"].append({
                    "function": fn_name, "object_class": expr.get("object_class"),
                    "path": expr.get("path"), "package": normalize_package(expr.get("path")),
                })
            elif kind == "EX_SoftObjectConst":
                package_acc["_soft_const_hits"].append({
                    "function": fn_name, "path": expr.get("path"),
                    "package": normalize_package(expr.get("path")),
                })
        walk_expr(e, cb)

        # Link timer handle assignment (`TimerVar -> <ReturnValue>`) in a second pass below.

    # Link timer return values / handle fields by scanning EX_Let lines in order.
    # Map local return var -> timer site
    return_to_timer = {}
    for idx, line, e in parsed:
        if e.get("kind") not in ("EX_Let", "EX_LetObj", "EX_LetBool"):
            continue
        var = e.get("Variable")
        assign = e.get("Assignment")
        if not isinstance(var, dict) or not isinstance(assign, dict):
            continue
        var_path = var.get("path")
        if assign.get("kind") == "EX_CallMath" and call_name(assign) and call_name(assign).get("function") == "K2_SetTimerDelegate":
            if var_path:
                return_to_timer[var_path] = local_timers[-1] if local_timers else None
    # direct assignment of local var to instance field handle
    for idx, line, e in parsed:
        if e.get("kind") not in ("EX_Let", "EX_LetObj", "EX_LetBool"):
            continue
        var = e.get("Variable")
        assign = e.get("Assignment")
        if not isinstance(var, dict) or not isinstance(assign, dict):
            continue
        if var.get("kind") == "EX_InstanceVariable" and assign.get("kind") == "EX_LocalVariable":
            src = assign.get("path")
            if src in return_to_timer and return_to_timer[src] is not None:
                return_to_timer[src]["timer_handle_field"] = var.get("path")
                return_to_timer[src]["timer_handle_assignment"] = "EX_Let instance property from delegate return value (observed bytecode)"
    # Also record return variable names on timers
    for var_path, site in return_to_timer.items():
        if site is not None:
            site["return_variable"] = var_path
    # Link clear/isvalid handle local variable names to timer return var
    for op in package_acc["timer_handle_ops"]:
        h = op.get("handle", {})
        if h.get("kind") == "local_variable" and h.get("name") in return_to_timer:
            site = return_to_timer[h["name"]]
            if site is not None:
                op["links_timer_return_variable"] = True

    local_function_info["evidence_counts"] = {}
    return local_function_info


def summarize_kismet(args) -> int:
    state_path = Path(args.state_probe)
    out_path = Path(args.out)
    raw = load_json(state_path)
    if raw.get("schema") != "dgps4.state_probe/1":
        print(f"warning: unexpected state_probe schema {raw.get('schema')}", file=sys.stderr)

    packages_out = []
    global_call_counts = collections.Counter()
    kind_totals = collections.Counter()
    total_functions = 0
    total_kismet_lines = 0

    for asset in raw.get("assets", []):
        pkg = asset.get("package")
        acc = {
            "call_counts": collections.Counter(),
            "delegate_binds": [],
            "visibility": [],
            "enable": [],
            "text_sets": [],
            "brush_sets": [],
            "style_calls": [],
            "property_sets": [],
            "animation_calls": [],
            "timers": [],
            "timer_handle_ops": [],
            "delays": [],
            "text_consts": [],
            "_object_const_hits": [],
            "_soft_const_hits": [],
        }
        functions = []
        for e in asset.get("exports", []):
            if e.get("kind") != "function":
                continue
            lines = e.get("kismet") or []
            total_functions += 1
            total_kismet_lines += len(lines)
            fi = analyze_function(pkg, e.get("name"), e.get("export_index"), lines, acc)
            functions.append(fi)

        # aggregate object / soft const hits with usage counts
        obj_agg = collections.OrderedDict()
        for h in acc["_object_const_hits"]:
            key = (h["object_class"], h["path"])
            rec = obj_agg.get(key)
            if rec is None:
                rec = {
                    "object_class": h["object_class"],
                    "path": h["path"],
                    "package": h["package"],
                    "is_script": is_script_path(h["path"]),
                    "script_module": script_module_from_path(h["path"]),
                    "usages": [],
                }
                obj_agg[key] = rec
            if h["function"] not in rec["usages"]:
                rec["usages"].append(h["function"])
        obj_list = list(obj_agg.values())
        for rec in obj_list:
            rec["usage_count"] = sum(1 for h in acc["_object_const_hits"]
                                     if h["object_class"] == rec["object_class"] and h["path"] == rec["path"])
        soft_agg = collections.OrderedDict()
        for h in acc["_soft_const_hits"]:
            key = h["path"]
            rec = soft_agg.get(key)
            if rec is None:
                rec = {"path": h["path"], "package": h["package"], "usages": []}
                soft_agg[key] = rec
            if h["function"] not in rec["usages"]:
                rec["usages"].append(h["function"])
        soft_list = list(soft_agg.values())

        global_call_counts.update(acc["call_counts"])
        for k in ("visibility", "enable", "text_sets", "brush_sets", "style_calls", "property_sets",
                  "animation_calls", "timers", "timer_handle_ops", "delays", "text_consts",
                  "delegate_binds"):
            kind_totals[k] += len(acc[k])
        kind_totals["object_consts_unique"] += len(obj_list)
        kind_totals["soft_object_consts_unique"] += len(soft_list)

        # Per-function summaries include only functions with evidence; all functions listed.
        pk = {
            "package": pkg,
            "asset_name": pkg.rsplit("/", 1)[-1],
            "kismet_lines": sum(f["kismet_lines"] for f in functions),
            "functions": functions,
            "call_counts": dict(sorted(acc["call_counts"].items(), key=lambda kv: (-kv[1], kv[0]))),
            "timers": acc["timers"],
            "timer_handle_ops": acc["timer_handle_ops"],
            "delays": acc["delays"],
            "visibility": acc["visibility"],
            "enable": acc["enable"],
            "text_sets": acc["text_sets"],
            "text_consts": acc["text_consts"],
            "brush_sets": acc["brush_sets"],
            "style_calls": acc["style_calls"],
            "property_sets": acc["property_sets"],
            "animation_calls": acc["animation_calls"],
            "delegate_binds": acc["delegate_binds"],
            "object_consts": obj_list,
            "soft_object_consts": soft_list,
        }
        packages_out.append(pk)

    packages_out.sort(key=lambda p: p["package"])
    doc = {
        "schema": EVIDENCE_SCHEMA,
        "tool": TOOL,
        "source": {
            "state_probe_schema": raw.get("schema"),
            "state_probe_tool": raw.get("tool"),
            "cue4parse_version": raw.get("cue4parse_version"),
            "engine": raw.get("engine"),
            "mappings": raw.get("mappings"),
            "requested_assets": raw.get("requested_count"),
            "loaded_assets": raw.get("loaded_count"),
            "failed_assets": raw.get("failed_count"),
            "source_file": state_path.name,
            "source_sha256": args.source_sha256 or sha256_file(state_path),
        },
        "method": (
            "Parsed every function export's Kismet expression lines from tools/gameplay/state_probe output; "
            "expression AST preserves expression classes, nested Parameters, EX_Context targets, StackNode "
            "references (called API), delegate binds, text/object constants and literals. No decompilation of "
            "control flow is attempted; raw_line samples are retained on binding sites for audit."
        ),
        "summary": {
            "packages": len(packages_out),
            "functions": total_functions,
            "kismet_lines": total_kismet_lines,
            "sites": dict(sorted(kind_totals.items())),
            "call_nodes_total": sum(global_call_counts.values()),
            "call_nodes_distinct": len(global_call_counts),
        },
        "global_call_counts": dict(sorted(global_call_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "packages": packages_out,
    }
    write_json(out_path, doc)
    print(f"[summarize-kismet] packages={len(packages_out)} functions={total_functions} lines={total_kismet_lines} -> {out_path}")
    print(f"[summarize-kismet] sites={json.dumps(doc['summary']['sites'], ensure_ascii=False)}")
    return 0


# ---------------------------------------------------------------------------
# build / check implementation
# ---------------------------------------------------------------------------

TREES_REL = "analysis/ui/recovered_widget_trees.json"
ASSETS_REL = "analysis/ui/widget_assets_map.json"
TREES_SCHEMA_REL = "schemas/ui/recovered_widget_trees.schema.json"
ASSETS_SCHEMA_REL = "schemas/ui/widget_assets_map.schema.json"

REQUIRED_SCREENS = [
    "language_select",
    "title",
    "menus",
    "settings",
    "pause",
    "bar_hud",
    "search",
    "result",
]

# Acceptance-screen -> shipped e06 screen groups.  "pause" is an alias for the
# shipped in-game GameMenu: no package filename or path contains "pause".
REQUIRED_SCREEN_GROUPS = {
    "language_select": ["boot"],
    "title": ["title"],
    "menus": ["game_menu"],
    "settings": ["settings"],
    "pause": ["game_menu"],
    "bar_hud": ["bar_drink", "main_hud"],
    "search": ["search_mode"],
    "result": ["result"],
}

REQUIRED_SCREEN_SELECTORS = {
    "language_select": "asset_name == 'WB_LanguageSelect'",
    "title": "primary screen group == 'title'",
    "menus": "primary screen group == 'game_menu'",
    "settings": "primary screen group == 'settings'",
    "pause": "primary screen group == 'game_menu' (shipped pause/menu alias)",
    "bar_hud": "screen group in {'bar_drink','main_hud'}",
    "search": "primary screen group == 'search_mode'",
    "result": "primary screen group == 'result'",
}

CLASS_ROLES = {
    "Texture2D": "texture",
    "Texture2DArray": "texture_array",
    "Font": "font",
    "SoundWave": "sound_wave",
    "SoundCue": "sound_cue",
    "Material": "material",
    "MaterialInstanceConstant": "material_instance",
    "MediaTexture": "media_texture",
    "MediaPlayer": "media_player",
    "FileMediaSource": "media_source",
    "NiagaraSystem": "niagara_system",
    "PaperSprite": "paper_sprite",
    "DataTable": "data_table",
    "WidgetBlueprintGeneratedClass": "widget_class_ref",
    "CBS_ScriptAsset": "script_asset",
    "Class": "class_ref",
    "BlueprintGeneratedClass": "class_ref",
    "BPFL_Common_C": "class_ref",
    "SoftObject": "soft_object_ref",
}


def file_record(root: Path, relpath: str) -> dict:
    p = root / relpath
    return {"path": relpath, "bytes": p.stat().st_size, "sha256": sha256_file(p)}


def layout_files_digest(root: Path, layout_index: dict):
    entries = []
    total_bytes = 0
    h = hashlib.sha256()
    for p in sorted(layout_index["packages"], key=lambda x: x["widget_output"]):
        relp = "analysis/ui/layouts/" + p["widget_output"]
        fp = root / relp
        fp_hash = sha256_file(fp)
        size = fp.stat().st_size
        total_bytes += size
        entries.append((relp, size, fp_hash))
        h.update(f"{relp}:{size}:{fp_hash}\n".encode("utf-8"))
    return {
        "path": "analysis/ui/layouts/widgets/**/*.json",
        "count": len(entries),
        "bytes": total_bytes,
        "manifest_sha256": h.hexdigest(),
        "files": [{"path": a, "bytes": b, "sha256": c} for a, b, c in entries],
    }


def verify_layout_files_digest(root: Path, recorded: dict):
    problems = []
    files = recorded.get("files")
    if not isinstance(files, list):
        return ["generated_from.widget_layouts.files missing"]
    h = hashlib.sha256()
    total = 0
    for rec in sorted(files, key=lambda x: x.get("path", "")):
        relp = rec.get("path", "")
        fp = root / relp
        if not fp.is_file():
            problems.append(f"missing layout file {relp}")
            continue
        size = fp.stat().st_size
        fp_hash = sha256_file(fp)
        total += size
        if size != rec.get("bytes") or fp_hash != rec.get("sha256"):
            problems.append(f"layout file changed since build: {relp}")
        h.update(f"{relp}:{size}:{fp_hash}\n".encode("utf-8"))
    if len(files) != recorded.get("count"):
        problems.append("layout file count mismatch")
    if total != recorded.get("bytes"):
        problems.append("layout total bytes mismatch")
    if h.hexdigest() != recorded.get("manifest_sha256"):
        problems.append("layout manifest digest mismatch")
    return problems


def _compact_hash_entry(h: dict) -> dict:
    return {
        "sha256": h.get("sha256"),
        "size": h.get("size"),
        "pak_path": h.get("pak_path"),
        "package_type": h.get("package_type"),
        "container_file": h.get("container_file"),
        "container_id": h.get("container_id"),
        "package_id": h.get("package_id"),
        "chunk_count": h.get("chunk_count"),
    }


def _parse_texture_fragment_asset(note: str):
    if not isinstance(note, str):
        return None
    for part in note.split(";"):
        part = part.strip()
        if part.startswith("asset="):
            return part[len("asset="):].strip()
    return None


def _sound_catalog_id_from_package(package: str, audio_inventory_paths: set):
    prefix = "/Game/Bacchus/Audio/"
    if package.startswith(prefix):
        return package[len(prefix):].lower()
    return None


def _derive_asset(package: str, classes: set, ctx: dict):
    """Return (roles, derived, notes) for one package."""
    roles = []
    derived = None
    notes = []
    cls_list = sorted(c for c in classes if c)

    # Widget package itself.
    if package in ctx["layout_packages"]:
        roles.append("widget")

    for cls in cls_list:
        role = CLASS_ROLES.get(cls)
        if role is None and cls.endswith("DataAsset"):
            role = "data_asset"
        if role and role not in roles:
            roles.append(role)

    # Texture lookup through the committed texture inventory.
    tex = ctx["texture_by_asset"].get(package)
    is_tex_class = any(c in ("Texture2D", "Texture2DArray") for c in cls_list)
    if tex is not None or is_tex_class:
        if "texture" not in roles and "texture_array" not in roles:
            if tex and tex.get("asset_class") == "Texture2DArray":
                roles.append("texture_array")
            else:
                roles.append("texture")
        frag = ctx["texture_fragment_by_asset"].get(package)
        if tex is None:
            derived = {"inventory_match": False, "fragment": frag}
            notes.append("package is referenced with a texture class but is absent from analysis/textures/texture_inventory.json")
        else:
            files = tex.get("converted_files") or []
            principal = None
            if tex.get("converted_filename"):
                principal = {
                    "filename": tex.get("converted_filename"),
                    "bytes": tex.get("converted_bytes"),
                    "sha256": tex.get("sha256"),
                }
            derived = {
                "inventory_match": True,
                "inventory_source": "analysis/textures/texture_inventory.json",
                "asset_class": tex.get("asset_class"),
                "export_class": tex.get("export_class"),
                "status": tex.get("status"),
                "width": tex.get("width"),
                "height": tex.get("height"),
                "slices": tex.get("slices"),
                "container_format": tex.get("container_format"),
                "decoded_pixel_format": tex.get("decoded_pixel_format"),
                "mip_count": tex.get("mip_count"),
                "virtual_texture": tex.get("virtual_texture"),
                "size_category": tex.get("size_category"),
                "converted_file_count": len(files),
                "converted_principal": principal,
                "converted_bytes_total": sum((f.get("bytes") or 0) for f in files) if files else tex.get("converted_bytes"),
                "bundle_fragment": (
                    {
                        "path": frag.get("path"),
                        "format": frag.get("format"),
                        "residency": frag.get("residency"),
                        "priority": frag.get("priority"),
                        "sha256": frag.get("sha256"),
                        "raw_size": frag.get("raw_size"),
                        "meta": frag.get("meta"),
                    }
                    if frag else None
                ),
            }

    # Font lookup through the committed font manifest (roles + wrappers).
    font_role = ctx["font_role_by_package"].get(package)
    font_wrapper = ctx["font_wrapper_by_package"].get(package)
    is_font_class = "Font" in cls_list
    if font_role is not None or font_wrapper is not None or is_font_class:
        if "font" not in roles:
            roles.append("font")
        if font_role is None and font_wrapper is None:
            derived = {"manifest_match": False}
            notes.append("Font package not present in data/ui/font_manifest.json roles/wrappers")
        else:
            fm = ctx["font_manifest"]
            faces = fm.get("faces") or {}
            atlas = ctx["font_atlas_manifest"]
            atlas_faces = atlas.get("faces") or {}
            unbaked = atlas.get("unbaked_faces") or {}

            def face_info(face_id):
                f = faces.get(face_id)
                if not f:
                    return {"id": face_id, "present": False}
                af = atlas_faces.get(face_id)
                rec = {
                    "id": face_id,
                    "present": True,
                    "stem": f.get("stem"),
                    "family": f.get("family"),
                    "style": f.get("style"),
                    "format": f.get("format"),
                    "kind": f.get("kind"),
                    "glyph_count": f.get("glyph_count"),
                    "cmap_codepoints": f.get("cmap_codepoints"),
                    "bytes": f.get("bytes"),
                    "sha256": f.get("sha256"),
                    "residency": f.get("residency"),
                    "priority": f.get("priority"),
                    "asset_path": f.get("asset_path"),
                    "source_asset": f.get("source_asset"),
                    "roles": f.get("roles"),
                }
                if af:
                    sizes = af.get("sizes") or {}
                    rec["atlas"] = {
                        "baked": True,
                        "roles": af.get("roles"),
                        "hhea": af.get("hhea"),
                        "replacement_codepoint": af.get("replacement_codepoint"),
                        "size_count": len(sizes),
                        "sizes_q4": sorted(int(k) for k in sizes.keys()),
                    }
                else:
                    rec["atlas"] = {"baked": False, "reason": unbaked.get(face_id)}
                return rec

            if font_role is not None:
                r = fm["roles"][font_role]
                default_face = r.get("default_face")
                fallback_faces = r.get("fallback_faces") or []
                derived = {
                    "manifest_match": True,
                    "manifest_source": "data/ui/font_manifest.json",
                    "role": font_role,
                    "kind": r.get("kind"),
                    "source_composite": r.get("source_composite"),
                    "asset_path": r.get("asset_path"),
                    "source_asset": r.get("source_asset"),
                    "cache_type": r.get("cache_type"),
                    "default_face": face_info(default_face) if default_face else None,
                    "fallback_faces": [face_info(f) for f in fallback_faces],
                    "default_typeface": r.get("default_typeface"),
                    "fallback_typeface": r.get("fallback_typeface"),
                    "subtypeface_count": len(r.get("subtypefaces") or []),
                }
            else:
                face_id = fm["wrappers"][font_wrapper]
                derived = {
                    "manifest_match": True,
                    "manifest_source": "data/ui/font_manifest.json",
                    "wrapper": font_wrapper,
                    "face": face_info(face_id),
                }
                # A wrapper can also be a role single-face (e.g. accent).
                role_hits = [rn for rn, rv in fm["roles"].items() if rv.get("asset_path") == package]
                if role_hits:
                    derived["role"] = role_hits[0]

    # SoundWave / SoundCue lookup through audio inventory + runtime catalog.
    sw = ctx["sound_wave_by_path"].get(package)
    sc = ctx["sound_cue_by_path"].get(package)
    is_sound = any(c in ("SoundWave", "SoundCue") for c in cls_list)
    if sw is not None or sc is not None or is_sound:
        if sw is not None:
            if "sound_wave" not in roles:
                roles.append("sound_wave")
            cat_id = _sound_catalog_id_from_package(package, ctx["sound_wave_paths"])
            cat = ctx["audio_catalog_by_id"].get(cat_id) if cat_id else None
            derived_snd = {
                "inventory_match": True,
                "asset_class": sw.get("sound_class") or "SoundWave",
                "category": sw.get("category"),
                "export_name": sw.get("export_name"),
                "duration_s": sw.get("duration_s"),
                "abeu": sw.get("abeu"),
                "streaming_chunks": sw.get("streaming_chunks"),
                "streaming_bytes": sw.get("streaming_bytes"),
                "ubulk_bytes": sw.get("ubulk_bytes"),
                "audio_catalog": (
                    {
                        "asset_id": cat.get("asset_id"),
                        "registry_path": cat.get("registry_path"),
                        "category": cat.get("category"),
                        "bus": cat.get("bus"),
                        "residency": cat.get("residency"),
                        "format": cat.get("format"),
                        "codec": cat.get("codec"),
                        "raw_size": cat.get("raw_size"),
                        "sha256": cat.get("sha256"),
                        "priority": cat.get("priority"),
                        "loop": cat.get("loop"),
                        "meta": cat.get("meta"),
                    }
                    if cat else None
                ),
            }
            if cat is None and package.startswith("/Game/Bacchus/Audio/"):
                notes.append("SoundWave not matched to data/audio/audio_catalog.json entry")
            derived = derived_snd
        elif sc is not None:
            if "sound_cue" not in roles:
                roles.append("sound_cue")
            derived = {
                "inventory_match": True,
                "asset_class": "SoundCue",
                "sound_class": sc.get("sound_class"),
                "exports": sc.get("exports"),
                "imports": sc.get("imports"),
                "targets": sc.get("targets"),
            }
        else:
            derived = {"inventory_match": False}
            notes.append("sound class reference absent from analysis/audio/audio_inventory.json")

    # File media source (movies) lookup.
    movie = ctx["movie_by_package"].get(package)
    is_fms = "FileMediaSource" in cls_list
    if movie is not None or is_fms:
        if "media_source" not in roles:
            roles.append("media_source")
        if movie is None:
            derived = {"inventory_match": False}
            notes.append("FileMediaSource package absent from analysis/video/video_inventory.json")
        else:
            vfrag = ctx["video_fragment_by_movie_rel"].get(movie.get("relative_path"))
            afms = ctx["audio_fms_by_path"].get(package)
            video = movie.get("video") or {}
            audio = movie.get("audio") or {}
            derived = {
                "inventory_match": True,
                "movie_name": movie.get("name"),
                "category": movie.get("category"),
                "relative_path": movie.get("relative_path"),
                "pak_path": movie.get("pak_path_relative_to_mount"),
                "data_size": movie.get("data_size"),
                "sha256": movie.get("sha256"),
                "container": {
                    k: (movie.get("container") or {}).get(k)
                    for k in ("format_name", "duration_seconds", "size_bytes", "major_brand", "faststart")
                },
                "video": {
                    k: video.get(k)
                    for k in ("codec_name", "profile", "width", "height", "pix_fmt", "avg_frame_rate",
                              "duration_seconds", "nb_frames")
                },
                "audio": {
                    k: audio.get(k)
                    for k in ("present", "codec_name", "sample_rate_hz", "channels", "duration_seconds")
                },
                "companion_asset": movie.get("companion_asset"),
                "referenced_by": movie.get("referenced_by"),
                "video_fragment": (
                    {
                        "path": vfrag.get("path"),
                        "sha256": vfrag.get("sha256"),
                        "raw_size": vfrag.get("raw_size"),
                        "meta": vfrag.get("meta"),
                        "note": vfrag.get("note"),
                    }
                    if vfrag else None
                ),
                "audio_inventory_media_source": (
                    {"url": afms.get("url"), "movie_rel": afms.get("movie_rel")} if afms else None
                ),
                "ps4_playback": movie.get("ps4_playback"),
            }

    # MediaPlayer lookup.
    mp = ctx["media_player_by_path"].get(package)
    if mp is not None or "MediaPlayer" in cls_list:
        if "media_player" not in roles:
            roles.append("media_player")
        if mp is None:
            derived = {"inventory_match": False}
            notes.append("MediaPlayer package absent from analysis/audio/audio_inventory.json media_players")
        else:
            derived = {
                "inventory_match": True,
                "asset_class": mp.get("asset_class"),
                "exports": mp.get("exports"),
                "imports": mp.get("imports"),
                "uasset_bytes": mp.get("uasset_bytes"),
                "source_link_note": (
                    "MediaPlayer uasset stores no FileMediaSource import; the played source is assigned at runtime "
                    "by Kismet/widget properties, so no static source link is asserted here."
                ),
            }

    # MediaTexture / materials / other assets without a committed derived decoder.
    if derived is None:
        if "MediaTexture" in cls_list:
            notes.append("MediaTexture: package hash and reference sites recorded; video texture content is produced by the media pipeline at runtime.")
        elif any(c in ("Material", "MaterialInstanceConstant") for c in cls_list):
            notes.append("Material/MIC: package hash and reference sites recorded; material shader/texture-parameter graph not decoded in this pass.")
        elif "NiagaraSystem" in cls_list:
            notes.append("NiagaraSystem: package hash and reference sites recorded; particle graph not decoded in this pass.")
        elif "PaperSprite" in cls_list:
            notes.append("PaperSprite: package hash and reference sites recorded; sprite/flipbook conversion is owned by flipbook/fx tasks.")
        elif "DataTable" in cls_list or any(c.endswith("DataAsset") for c in cls_list):
            notes.append("Game data asset: package hash and reference sites recorded; table contents belong to gameplay data tasks.")
        elif "CBS_ScriptAsset" in cls_list:
            notes.append("EventScript asset: package hash and reference sites recorded; script bytecode belongs to EventScript VM tasks.")
        elif any(c in ("Class", "BlueprintGeneratedClass", "BPFL_Common_C") for c in cls_list):
            notes.append("Class/Blueprint reference: package hash and reference sites recorded.")

    if not roles:
        roles.append("other")

    return roles, derived, notes


def _json_schema_type_ok(value, t: str) -> bool:
    if t == "object":
        return isinstance(value, dict)
    if t == "array":
        return isinstance(value, list)
    if t == "string":
        return isinstance(value, str)
    if t == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if t == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if t == "boolean":
        return isinstance(value, bool)
    if t == "null":
        return value is None
    return True


def validate_schema(instance, schema, root_schema=None, path="$"):
    """Compact Draft 2020-12 subset validator (stdlib only, local $ref)."""
    if root_schema is None:
        root_schema = schema
    errors = []
    if schema is True or schema == {}:
        return errors
    if schema is False:
        return [f"{path}: schema is false"]
    if not isinstance(schema, dict):
        return [f"{path}: invalid schema"]
    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/"):
            return [f"{path}: unsupported non-local $ref {ref}"]
        target = root_schema
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if isinstance(target, dict) and part in target:
                target = target[part]
            else:
                return [f"{path}: unresolved $ref {ref}"]
        errors.extend(validate_schema(instance, target, root_schema, path))
        return errors
    t = schema.get("type")
    if t is not None:
        types = t if isinstance(t, list) else [t]
        if not any(_json_schema_type_ok(instance, tt) for tt in types):
            return [f"{path}: expected type {t}, got {type(instance).__name__}"]
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {instance!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: value {instance!r} not in enum")
    if "allOf" in schema:
        for i, sub in enumerate(schema["allOf"]):
            errors.extend(validate_schema(instance, sub, root_schema, f"{path}.allOf[{i}]"))
    if "anyOf" in schema:
        ok = any(not validate_schema(instance, sub, root_schema, path) for sub in schema["anyOf"])
        if not ok:
            errors.append(f"{path}: does not match anyOf")
    if "oneOf" in schema:
        n = sum(1 for sub in schema["oneOf"] if not validate_schema(instance, sub, root_schema, path))
        if n != 1:
            errors.append(f"{path}: matches {n} oneOf branches (expected 1)")
    if "not" in schema and not validate_schema(instance, schema["not"], root_schema, path):
        errors.append(f"{path}: matches forbidden 'not' schema")
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: string shorter than minLength {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: string longer than maxLength {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: string does not match pattern {schema['pattern']}")
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} > maximum {schema['maximum']}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: array shorter than minItems {schema['minItems']}")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: array longer than maxItems {schema['maxItems']}")
        if schema.get("uniqueItems") and len({json.dumps(x, sort_keys=True) for x in instance}) != len(instance):
            errors.append(f"{path}: array items are not unique")
        if "items" in schema:
            item_schema = schema["items"]
            for i, item in enumerate(instance):
                errors.extend(validate_schema(item, item_schema, root_schema, f"{path}[{i}]"))
    if isinstance(instance, dict):
        required = schema.get("required") or []
        for k in required:
            if k not in instance:
                errors.append(f"{path}: missing required property '{k}'")
        props = schema.get("properties") or {}
        addl = schema.get("additionalProperties", True)
        if "minProperties" in schema and len(instance) < schema["minProperties"]:
            errors.append(f"{path}: fewer than minProperties {schema['minProperties']}")
        if "maxProperties" in schema and len(instance) > schema["maxProperties"]:
            errors.append(f"{path}: more than maxProperties {schema['maxProperties']}")
        for k, v in instance.items():
            if k in props:
                errors.extend(validate_schema(v, props[k], root_schema, f"{path}.{k}"))
            elif addl is False:
                errors.append(f"{path}: additional property '{k}' is not allowed")
            elif isinstance(addl, dict):
                errors.extend(validate_schema(v, addl, root_schema, f"{path}.{k}"))
    return errors


def _title_from_package(pkg: str) -> str:
    return pkg.rsplit("/", 1)[-1] if pkg else pkg


def _resolve_widget_target(target: dict, name_to_path: dict):
    if not isinstance(target, dict):
        return {"scope": "unresolved"}
    kind = target.get("kind")
    if kind in ("instance_variable",):
        name = target.get("name")
        if name in name_to_path:
            return {"scope": "widget_node", "widget_path": name_to_path[name]}
        return {"scope": "dynamic_local_variable", "variable": name}
    if kind in ("implicit_self", "self"):
        return {"scope": "user_widget_root"}
    if kind == "context":
        obj = target.get("object") or {}
        return _resolve_widget_target(obj, name_to_path)
    if kind == "local_variable":
        return {"scope": "dynamic_local_variable", "variable": target.get("name")}
    return {"scope": "unresolved", "target_kind": kind}


def _enrich_target_site(site: dict, name_to_path: dict) -> dict:
    out = copy.deepcopy(site)
    res = _resolve_widget_target(site.get("target"), name_to_path)
    out["target_resolution"] = res
    if res.get("widget_path"):
        out["target_widget_path"] = res["widget_path"]
    return out


def _animation_target(binding: dict, widget_names: dict, widget_by_export: dict):
    if binding.get("is_root_widget"):
        return {
            "scope": "user_widget_root",
            "note": "bIsRootWidget=true: targets the UserWidget instance itself, not a node in the widget tree",
        }
    wn = binding.get("widget_name")
    if wn in widget_names:
        return {"scope": "widget_node", "widget_path": widget_names[wn]}
    m = re.search(r"_(\d+)$", wn or "")
    if m and int(m.group(1)) in widget_by_export:
        return {"scope": "widget_node", "widget_path": widget_by_export[int(m.group(1))], "resolved_by": "export_index_suffix"}
    return {"scope": "unresolved"}


def build_assets_map(root: Path, layout_index: dict, layout_entries: list, evidence: dict,
                     hashes_doc: dict, loc_map: dict, loc_data: dict,
                     texture_inv: dict, texture_frag: dict, font_manifest: dict,
                     font_atlas: dict, audio_inv: dict, audio_catalog: dict,
                     video_inv: dict, video_frag: dict, b06_inv: dict):
    layouts_by_package = {p["package"]: (p, relp, d) for p, relp, d in layout_entries}
    layout_package_names = set(layouts_by_package)

    texture_by_asset = {t.get("asset_path"): t for t in texture_inv.get("textures", []) if t.get("asset_path")}
    texture_fragment_by_asset = {}
    for e in texture_frag.get("entries", []):
        asset = _parse_texture_fragment_asset(e.get("note"))
        if asset:
            texture_fragment_by_asset[asset] = e

    font_role_by_package = {v.get("asset_path"): k for k, v in (font_manifest.get("roles") or {}).items() if v.get("asset_path")}
    font_wrapper_by_package = {}
    for wrapper in (font_manifest.get("wrappers") or {}):
        font_wrapper_by_package[f"/Game/Bacchus/Gameplay/Font/{wrapper}"] = wrapper

    sound_wave_by_path = {x.get("internal_path"): x for x in audio_inv.get("sound_waves", []) if x.get("internal_path")}
    sound_cue_by_path = {x.get("internal_path"): x for x in audio_inv.get("sound_cues", []) if x.get("internal_path")}
    audio_catalog_by_id = {e.get("asset_id", "").lower(): e for e in audio_catalog.get("entries", []) if e.get("asset_id")}
    media = audio_inv.get("media") or {}
    audio_fms_by_path = {x.get("internal_path"): x for x in media.get("file_media_sources", []) if x.get("internal_path")}
    media_player_by_path = {x.get("internal_path"): x for x in media.get("media_players", []) if x.get("internal_path")}
    movie_by_package = {m.get("movie_package_path"): m for m in video_inv.get("movies", []) if m.get("movie_package_path")}
    video_fragment_by_movie_rel = {}
    for e in video_frag.get("entries", []):
        note = e.get("note") or ""
        for m in video_inv.get("movies", []):
            rel = m.get("relative_path")
            if rel and rel in note:
                video_fragment_by_movie_rel[rel] = e
                break

    ctx = {
        "layout_packages": layout_package_names,
        "texture_by_asset": texture_by_asset,
        "texture_fragment_by_asset": texture_fragment_by_asset,
        "font_manifest": font_manifest,
        "font_role_by_package": font_role_by_package,
        "font_wrapper_by_package": font_wrapper_by_package,
        "font_atlas_manifest": font_atlas,
        "sound_wave_by_path": sound_wave_by_path,
        "sound_cue_by_path": sound_cue_by_path,
        "sound_wave_paths": set(sound_wave_by_path),
        "audio_catalog_by_id": audio_catalog_by_id,
        "movie_by_package": movie_by_package,
        "video_fragment_by_movie_rel": video_fragment_by_movie_rel,
        "audio_fms_by_path": audio_fms_by_path,
        "media_player_by_path": media_player_by_path,
    }

    hash_by_package = {a.get("package"): a for a in hashes_doc.get("assets", []) if a.get("package")}

    assets = {}

    def ensure_entry(package: str):
        e = assets.get(package)
        if e is None:
            e = {
                "package": package,
                "asset_name": _title_from_package(package),
                "roles": [],
                "classes": [],
                "observed_classes": [],
                "class_evidence": {},
                "hash": None,
                "references": {"layout": [], "kismet": []},
                "widget_packages": [],
                "widget": None,
                "derived": None,
                "notes": [],
            }
            assets[package] = e
        return e

    # 1. widget packages themselves
    for p, relp, d in layout_entries:
        pkg = p["package"]
        e = ensure_entry(pkg)
        e["widget"] = {
            "file": p.get("file"),
            "widget_output": p.get("widget_output"),
            "class": p.get("class"),
            "parent_class": p.get("parent_class"),
            "root_widget": d.get("root_widget"),
            "screen_primary": p.get("screen_primary"),
            "screen_groups": p.get("screen_groups"),
            "counts": p.get("counts"),
        }

    # 2. layout asset_refs
    for p, relp, d in layout_entries:
        src_pkg = p["package"]
        for r in d.get("asset_refs", []):
            pkg = normalize_package(r.get("path"))
            if not pkg:
                continue
            if is_script_path(pkg):
                continue
            e = ensure_entry(pkg)
            raw_cls = r.get("class")
            cls = raw_cls
            inferred = None
            if cls is None:
                if pkg in layout_package_names:
                    cls = "WidgetBlueprintGeneratedClass"
                    inferred = "target package is one of the 101 extracted widget Blueprints"
                elif pkg in texture_by_asset:
                    cls = texture_by_asset[pkg].get("asset_class") or "Texture2D"
                    inferred = "target package present in analysis/textures/texture_inventory.json"
            ref = {
                "widget_package": src_pkg,
                "widget_asset_name": p.get("asset_name"),
                "reference_name": r.get("name"),
                "object_path": r.get("path"),
                "class": cls,
                "raw_class": raw_cls,
                "kind": r.get("kind"),
                "referenced_by": r.get("referenced_by", []),
            }
            if inferred:
                ref["class_inferred"] = inferred
            e["references"]["layout"].append(ref)
            if src_pkg not in e["widget_packages"]:
                e["widget_packages"].append(src_pkg)
            if cls and cls not in e["observed_classes"]:
                e["observed_classes"].append(cls)

    # 3. Kismet object / soft object constants
    for pk in evidence.get("packages", []):
        src_pkg = pk.get("package")
        for o in pk.get("object_consts", []):
            if o.get("is_script"):
                continue
            pkg = o.get("package")
            if not pkg:
                continue
            e = ensure_entry(pkg)
            cls = o.get("object_class") or "SoftObject"
            ref = {
                "widget_package": src_pkg,
                "widget_asset_name": pk.get("asset_name"),
                "object_class": cls,
                "object_path": o.get("path"),
                "usages": o.get("usages", []),
                "usage_count": o.get("usage_count", 0),
            }
            e["references"]["kismet"].append(ref)
            if src_pkg not in e["widget_packages"]:
                e["widget_packages"].append(src_pkg)
            if cls not in e["observed_classes"]:
                e["observed_classes"].append(cls)
        for o in pk.get("soft_object_consts", []):
            pkg = o.get("package")
            if not pkg:
                continue
            e = ensure_entry(pkg)
            cls = "SoftObject"
            ref = {
                "widget_package": src_pkg,
                "widget_asset_name": pk.get("asset_name"),
                "object_class": cls,
                "object_path": o.get("path"),
                "usages": o.get("usages", []),
                "usage_count": len(o.get("usages", [])),
                "kind": "soft_object_const",
            }
            e["references"]["kismet"].append(ref)
            if src_pkg not in e["widget_packages"]:
                e["widget_packages"].append(src_pkg)
            if cls not in e["observed_classes"]:
                e["observed_classes"].append(cls)

    unresolved = []
    warnings = []
    for pkg in sorted(assets):
        e = assets[pkg]
        observed = list(e["observed_classes"])
        classes = set(observed)
        if pkg in layout_package_names:
            classes.add("WidgetBlueprintGeneratedClass")
        # Infer classes for null-class soft refs that landed in kismet/layout.
        inferred_classes = []
        if not observed:
            if pkg in layout_package_names:
                inferred_classes.append(("WidgetBlueprintGeneratedClass", "target package is a widget Blueprint"))
            elif pkg in texture_by_asset:
                inferred_classes.append((texture_by_asset[pkg].get("asset_class") or "Texture2D", "target package present in texture inventory"))
            elif pkg in font_role_by_package or pkg in font_wrapper_by_package:
                inferred_classes.append(("Font", "target package present in font manifest"))
            elif pkg in movie_by_package:
                inferred_classes.append(("FileMediaSource", "target package present in video inventory"))
            for c, why in inferred_classes:
                classes.add(c)
                e["class_evidence"][c] = why
        e["classes"] = sorted(classes)
        e["observed_classes"] = sorted(set(observed))
        e["class_evidence"].update({c: "observed in layout asset_refs / Kismet object constants" for c in sorted(set(observed))})

        h = hash_by_package.get(pkg)
        if h is None:
            unresolved.append({"package": pkg, "issue": "missing from analysis/ui/ui_asset_hashes.json"})
        else:
            e["hash"] = _compact_hash_entry(h)

        roles, derived, notes = _derive_asset(pkg, set(e["classes"]), ctx)
        e["roles"] = roles
        e["derived"] = derived
        e["notes"] = notes
        e["reference_count"] = len(e["references"]["layout"]) + len(e["references"]["kismet"])
        e["widget_packages"] = sorted(set(e["widget_packages"]))
        if any(n for n in notes):
            warnings.append({"package": pkg, "classes": e["classes"], "notes": notes})

    asset_list = [assets[k] for k in sorted(assets)]
    by_role = collections.Counter()
    by_class = collections.Counter()
    derived_counts = collections.Counter()
    for e in asset_list:
        for r in e["roles"]:
            by_role[r] += 1
        for c in e["classes"]:
            by_class[c] += 1
        d = e["derived"] or {}
        if e["roles"] and any(r in e["roles"] for r in ("texture", "texture_array")) and d.get("inventory_match"):
            derived_counts["textures_inventory_resolved"] += 1
            if d.get("bundle_fragment"):
                derived_counts["textures_fragment_resolved"] += 1
        if "font" in e["roles"] and d.get("manifest_match"):
            derived_counts["fonts_manifest_resolved"] += 1
        if "sound_wave" in e["roles"]:
            derived_counts["sound_waves_inventory_resolved"] += 1
            if (d.get("audio_catalog") is not None):
                derived_counts["sound_waves_catalog_resolved"] += 1
        if "sound_cue" in e["roles"] and d.get("inventory_match"):
            derived_counts["sound_cues_resolved"] += 1
        if "media_source" in e["roles"] and d.get("inventory_match"):
            derived_counts["movies_resolved"] += 1
            if d.get("video_fragment"):
                derived_counts["movies_video_fragment_resolved"] += 1
        if "media_player" in e["roles"] and d.get("inventory_match"):
            derived_counts["media_players_resolved"] += 1

    # Script modules referenced by Kismet object constants.
    script_paths = collections.defaultdict(set)
    for pk in evidence.get("packages", []):
        for o in pk.get("object_consts", []):
            if o.get("is_script"):
                mod = o.get("script_module") or script_module_from_path(o.get("path"))
                if mod:
                    script_paths[mod].add(o.get("path"))
    script_modules = []
    for mod in sorted(script_paths):
        script_modules.append({
            "module": mod,
            "hint": SCRIPT_MODULE_HINTS.get(mod, "not catalogued in SCRIPT_MODULE_HINTS"),
            "script_paths": sorted(script_paths[mod]),
            "script_path_count": len(script_paths[mod]),
        })

    # Explicit gaps (asset side).
    no_decoder_roles = {"material", "material_instance", "media_texture", "niagara_system", "paper_sprite", "data_table", "data_asset", "script_asset"}
    no_decoder = [e["package"] for e in asset_list if any(r in no_decoder_roles for r in e["roles"])]
    gaps = []
    if no_decoder:
        gaps.append({
            "id": "asset_payloads_without_committed_decoder",
            "summary": f"{len(no_decoder)} referenced non-widget package(s) have real package paths + payload SHA-256 + reference sites, but their payload graph is not decoded by this task.",
            "evidence": {"count": len(no_decoder), "packages": no_decoder},
            "next_step": "Consume package hashes/paths from this map; material/flipbook/data/script subsystems own their own payload decoders.",
        })
    zero_hash = [e["package"] for e in asset_list if not e["hash"]]
    if zero_hash:
        gaps.append({
            "id": "assets_missing_hash",
            "summary": f"{len(zero_hash)} package(s) lack a payload hash in analysis/ui/ui_asset_hashes.json.",
            "evidence": {"packages": zero_hash},
            "next_step": "Re-run tools/ue5/ui_asset_hash_probe over the missing packages.",
        })
    mp_no_link = [e["package"] for e in asset_list if "media_player" in e["roles"]]
    if mp_no_link:
        gaps.append({
            "id": "media_player_runtime_source_binding",
            "summary": f"{len(mp_no_link)} MediaPlayer package(s) have no serialized FileMediaSource import; the played movie is assigned at runtime.",
            "evidence": {"packages": mp_no_link, "detail": "analysis/audio/audio_inventory.json media_players[].imports is empty"},
            "next_step": "Recover the Kismet/widget property assignments that open each MediaPlayer source at runtime.",
        })
    unresolved_tex_frag = [e["package"] for e in asset_list
                           if e["derived"] and e["derived"].get("inventory_match") and "bundle_fragment" in e["derived"]
                           and e["derived"].get("bundle_fragment") is None]
    if unresolved_tex_frag:
        gaps.append({
            "id": "texture_fragment_missing",
            "summary": f"{len(unresolved_tex_frag)} texture package(s) have texture_inventory metadata but no matching texture_fragment runtime entry.",
            "evidence": {"packages": unresolved_tex_frag},
            "next_step": "Check tools/textures conversion / texture_fragment for the skipped texture classes.",
        })

    b06_ext = {r.get("package") for r in (b06_inv.get("external_references") or []) if r.get("package")}
    layout_ref_packages = {normalize_package(r.get("path")) for p, _, d in layout_entries for r in d.get("asset_refs", [])}
    layout_ref_packages = {p for p in layout_ref_packages if p and not is_script_path(p)}
    kismet_ref_packages = {e["package"] for e in asset_list if e["references"]["kismet"]}
    widget_ref_packages = {p for p in layout_ref_packages | kismet_ref_packages if p in layout_package_names}

    doc = {
        "schema": ASSETS_SCHEMA,
        "tool": TOOL,
        "version": VERSION,
        "hash_method": "sha256 of the decompressed .uasset package payload bytes (CUE4Parse package data), see analysis/ui/ui_asset_hashes.json; derived texture/font/audio/video artifact hashes are recorded separately under derived.*",
        "summary": {
            "total_assets": len(asset_list),
            "widget_packages": len(layout_package_names),
            "referenced_packages": len(asset_list) - len(layout_package_names),
            "hashed_packages": sum(1 for e in asset_list if e["hash"]),
            "total_package_payload_bytes": sum((e["hash"]["size"] or 0) for e in asset_list if e["hash"]),
            "by_role": dict(sorted(by_role.items())),
            "by_class": dict(sorted(by_class.items())),
            "derived": dict(sorted(derived_counts.items())),
            "layout_reference_edges": sum(len(e["references"]["layout"]) for e in asset_list),
            "layout_reference_occurrences": sum(len(r.get("referenced_by") or []) for e in asset_list for r in e["references"]["layout"]),
            "kismet_reference_edges": sum(len(e["references"]["kismet"]) for e in asset_list),
            "unresolved_count": len(unresolved),
            "gap_count": len(gaps),
            "b06_external_reference_packages": len(b06_ext),
            "b06_overlap_with_layout_refs": len(b06_ext & layout_ref_packages),
            "layout_refs_also_widget_packages": len(widget_ref_packages),
        },
        "script_modules": script_modules,
        "assets": asset_list,
        "unresolved": unresolved,
        "warnings": warnings,
        "gaps": gaps,
    }
    return doc


def build_trees(root: Path, layout_index: dict, layout_entries: list, evidence: dict,
                hashes_doc: dict, loc_map: dict, loc_data: dict, b06_inv: dict,
                assets_doc: dict, generated_from: dict):
    evidence_by_package = {p["package"]: p for p in evidence.get("packages", [])}
    hash_by_package = {a.get("package"): a for a in hashes_doc.get("assets", []) if a.get("package")}
    loc_key_index = loc_map.get("key_index") or {}
    loc_entries = loc_data.get("entries") or {}
    languages = loc_data.get("languages") or []
    default_language = loc_data.get("default_language") or "en"

    # Cross-check normalized asset packages against the asset map.
    asset_index = {a["package"]: a for a in assets_doc.get("assets", [])}

    used_localization = {}
    loc_resolution_counts = collections.Counter()
    unresolved_loc = []

    def resolve_text_const(key, table, namespace):
        if not key:
            return None
        ki = loc_key_index.get(key)
        if ki and isinstance(ki, dict):
            ns = ki.get("namespace") or namespace
            entry_key = f"{ns}.{key}" if ns else key
            vals = loc_entries.get(entry_key)
            if vals is not None:
                used_localization[entry_key] = {
                    "key": key,
                    "namespace": ns,
                    "table": ki.get("table"),
                    "values": {lang: vals.get(lang) for lang in languages if lang in vals},
                }
                return {
                    "kind": "localized_key",
                    "resolved": True,
                    "namespace": ns,
                    "table": ki.get("table"),
                    "entry_key": entry_key,
                    "default_language_text": vals.get(default_language),
                    "languages_with_value": len([l for l in languages if l in vals]),
                }
        return {
            "kind": "unresolved_key",
            "resolved": False,
            "namespace": namespace,
            "table": table,
            "entry_key": None,
        }

    # Pre-scan localization usage from layout texts so global entries include all.
    for p, relp, d in layout_entries:
        for t in d.get("texts", []):
            if t.get("history_type") == "StringTableEntry":
                resolve_text_const(t.get("key"), t.get("table"), t.get("namespace"))

    # Screens summary (all 17 groups from e06 index/screens membership).
    screen_ids = list(layout_index.get("screen_order") or [])
    screens = []
    for sid in screen_ids:
        members = [(p, d) for p, _, d in layout_entries if sid in (p.get("screen_groups") or [])]
        primaries = [(p, d) for p, d in members if p.get("screen_primary") == sid]
        total = {
            "widgets": sum(p["counts"]["widgets"] for p, _ in members),
            "widget_slots": sum(p["counts"]["widget_slots"] for p, _ in members),
            "texts": sum(p["counts"]["texts"] for p, _ in members),
            "animations": sum(p["counts"]["animations"] for p, _ in members),
            "asset_refs": sum(p["counts"]["asset_refs"] for p, _ in members),
        }
        screens.append({
            "id": sid,
            "package_count": len(members),
            "primary_package_count": len(primaries),
            "secondary_package_count": len(members) - len(primaries),
            "primary_packages": [p["package"] for p, _ in primaries],
            "all_packages": [p["package"] for p, _ in members],
            "totals": total,
        })
    screen_by_id = {s["id"]: s for s in screens}

    # Required acceptance screens.
    pause_evidence_packages = [p["package"] for p, _, _ in layout_entries
                               if p.get("asset_name") == "WB_GameMenu"]
    pause_name_hits = [p["asset_name"] for p, _, _ in layout_entries if "pause" in p.get("asset_name", "").lower()]
    required_screens = []
    for req in REQUIRED_SCREENS:
        groups = REQUIRED_SCREEN_GROUPS[req]
        if req == "language_select":
            matched = [(p, d) for p, _, d in layout_entries if p.get("asset_name") == "WB_LanguageSelect"]
        elif req == "pause":
            matched = [(p, d) for p, _, d in layout_entries if p.get("asset_name") == "WB_GameMenu"]
        elif req in ("menus", "settings", "search", "result"):
            matched = [(p, d) for p, _, d in layout_entries if p.get("screen_primary") in groups]
        else:
            # title: primary packages; bar_hud: every member of both groups
            if req == "title":
                matched = [(p, d) for p, _, d in layout_entries if p.get("screen_primary") in groups]
            else:
                matched = [(p, d) for p, _, d in layout_entries
                           if any(g in (p.get("screen_groups") or []) for g in groups)]
        group_packages = []
        for g in groups:
            s = screen_by_id.get(g)
            if s:
                for pkg in s["all_packages"]:
                    if pkg not in group_packages:
                        group_packages.append(pkg)
        entry = {
            "required": req,
            "status": "covered" if matched else "missing",
            "screen_groups": groups,
            "selector": REQUIRED_SCREEN_SELECTORS[req],
            "matched_packages": [p["package"] for p, _ in matched],
            "matched_asset_names": [p["asset_name"] for p, _ in matched],
            "group_packages": group_packages,
            "matched_counts": {
                "packages": len(matched),
                "widgets": sum(p["counts"]["widgets"] for p, _ in matched),
                "widget_slots": sum(p["counts"]["widget_slots"] for p, _ in matched),
                "texts": sum(p["counts"]["texts"] for p, _ in matched),
                "animations": sum(p["counts"]["animations"] for p, _ in matched),
                "asset_refs": sum(p["counts"]["asset_refs"] for p, _ in matched),
            },
        }
        if req == "pause":
            entry["note"] = (
                "No shipped widget package name or path contains 'pause'. The in-game pause/menu screen is the "
                "'game_menu' group led by WB_GameMenu (class WB_GameMenu_C, parent BCS_GameMenuWidget) with "
                "WB_GameMenu_OpenButton / WB_GameMenu_QuitDialogue / WB_GameMenu_SoulButton / WB_TrickList* and the "
                "settings packages as secondary members. Kismet in these packages references IsGamePaused, "
                "RunGameMenuScript, SyncGamePause and SetMenuInputLocked."
            )
            entry["evidence"] = {
                "pause_named_package_hits": pause_name_hits,
                "wb_gamemenu_packages": pause_evidence_packages,
                "game_menu_group_package_count": len(group_packages),
            }
        required_screens.append(entry)

    # Per-package records.
    packages_out = []
    site_totals = collections.Counter()
    target_resolution_counts = collections.Counter()
    animation_counts = collections.Counter()
    text_totals = collections.Counter()
    total_widgets = total_slots = 0
    slot_class_counts = collections.Counter()
    missing_widget_targets = []

    for p, relp, d in layout_entries:
        pkg = p["package"]
        ev = evidence_by_package.get(pkg) or {}
        h = hash_by_package.get(pkg)

        # Widget nodes (already normalized in layout e06).
        widgets = d.get("widgets") or []
        total_widgets += len(widgets)
        name_to_path = {}
        widget_by_export = {}
        for w in widgets:
            name_to_path[w["name"]] = w["path"]
            widget_by_export[w["export_index"]] = w["path"]
            if w.get("slot"):
                slot_class_counts[w["slot"].get("class")] += 1
                total_slots += 1

        # Enrich texts.
        texts_out = []
        for t in d.get("texts", []):
            rec = copy.deepcopy(t)
            ht = t.get("history_type")
            if ht == "StringTableEntry":
                res = resolve_text_const(t.get("key"), t.get("table"), t.get("namespace"))
                rec["resolution"] = res
                loc_resolution_counts["localized_key_resolved" if res and res.get("resolved") else "localized_key_unresolved"] += 1
                if not (res and res.get("resolved")):
                    unresolved_loc.append({"package": pkg, "location": t.get("location"), "key": t.get("key"), "table": t.get("table")})
                text_totals["localized_key"] += 1
            elif ht == "Base":
                rec["resolution"] = {"kind": "literal_base", "resolved": False, "note": "FText Base: cooked source literal, key is a GUID-like FText history id, not a string-table key"}
                text_totals["literal_base"] += 1
            elif ht == "None":
                txt = t.get("text") or t.get("culture_invariant_string") or ""
                if txt:
                    rec["resolution"] = {"kind": "literal_culture_invariant", "resolved": False, "note": "CultureInvariant FText literal"}
                    text_totals["literal_culture_invariant"] += 1
                else:
                    rec["resolution"] = {"kind": "empty_default", "resolved": False, "note": "Empty FText on a CDO/default property"}
                    text_totals["empty_default"] += 1
            else:
                rec["resolution"] = {"kind": "unclassified", "resolved": False}
                text_totals["unclassified"] += 1
            texts_out.append(rec)

        # Enrich animations with resolved binding targets.
        animations_out = []
        for a in d.get("animations", []):
            arec = copy.deepcopy(a)
            for b in arec.get("animation_bindings", []):
                tgt = _animation_target(b, name_to_path, widget_by_export)
                b["target"] = tgt
                animation_counts[f"binding_{tgt['scope']}"] += 1
                animation_counts["animation_bindings"] += 1
            for binding in arec.get("bindings", []):
                animation_counts["bindings"] += 1
                for tr in binding.get("tracks", []):
                    animation_counts["tracks"] += 1
                    for sec in tr.get("sections", []):
                        for ch_name, curves in (sec.get("channels") or {}).items():
                            for c in curves:
                                animation_counts["keyframes"] += len(c.get("keys") or [])
            animation_counts["animations"] += 1
            animations_out.append(arec)

        # Kismet binding sites: compact copy of blueprint evidence enriched with target resolution.
        def copy_site_list(name):
            out = []
            for site in ev.get(name, []) or []:
                s = _enrich_target_site(site, name_to_path)
                out.append(s)
                res = s.get("target_resolution", {})
                target_resolution_counts[f"{name}:{res.get('scope')}"] += 1
                if res.get("scope") not in ("widget_node", "user_widget_root"):
                    missing_widget_targets.append({
                        "category": name, "package": pkg, "function": site.get("function"),
                        "target": site.get("target"), "resolution": res,
                    })
            site_totals[name] += len(out)
            return out

        bindings = {
            "evidence_source": "analysis/ui/blueprint_evidence.json",
            "blueprint_evidence_package": pkg,
            "evidence_counts": {
                "functions": len(ev.get("functions", [])),
                "kismet_lines": ev.get("kismet_lines", 0),
            },
            "functions": [
                {"name": f.get("name"), "export_index": f.get("export_index"), "kismet_lines": f.get("kismet_lines")}
                for f in ev.get("functions", [])
            ],
            "call_counts": ev.get("call_counts") or {},
            "visibility": copy_site_list("visibility"),
            "enable": copy_site_list("enable"),
            "text_sets": copy_site_list("text_sets"),
            "brush_sets": copy_site_list("brush_sets"),
            "style_calls": copy_site_list("style_calls"),
            "property_sets": copy_site_list("property_sets"),
            "timers": copy.deepcopy(ev.get("timers") or []),
            "timer_handle_ops": copy.deepcopy(ev.get("timer_handle_ops") or []),
            "delays": copy.deepcopy(ev.get("delays") or []),
            "delegate_binds": copy.deepcopy(ev.get("delegate_binds") or []),
            "animation_calls": copy.deepcopy(ev.get("animation_calls") or []),
            "text_consts": copy.deepcopy(ev.get("text_consts") or []),
            "object_consts": copy.deepcopy(ev.get("object_consts") or []),
            "soft_object_consts": copy.deepcopy(ev.get("soft_object_consts") or []),
            "counts": {},
        }

        # Enrich animation calls.
        anim_names = {}
        for a in d.get("animations", []):
            anim_names[a["name"]] = a["name"]
            if a.get("display_label"):
                anim_names[a["display_label"]] = a["name"]
            stripped = re.sub(r"_INST$", "", a["name"])
            anim_names.setdefault(stripped, a["name"])
        for site in bindings["animation_calls"]:
            args = site.get("args") or []
            a0 = args[0] if args else {}
            nm = a0.get("name") if isinstance(a0, dict) else None
            if nm and nm in anim_names:
                site["animation_resolution"] = {"scope": "animation", "animation_name": anim_names[nm]}
            elif nm and nm.startswith("CallFunc_NewPlayAnimationProxyObject"):
                site["animation_resolution"] = {"scope": "runtime_proxy", "proxy_variable": nm}
            elif isinstance(a0, dict) and a0.get("kind") == "const":
                site["animation_resolution"] = {"scope": "dynamic_expression"}
            else:
                site["animation_resolution"] = {"scope": "unresolved", "argument0": a0}
            animation_counts["animation_call_" + site["animation_resolution"]["scope"]] += 1

        # Enrich Kismet text constants.
        for site in bindings["text_consts"]:
            key = site.get("key")
            table = site.get("table")
            ns = site.get("namespace")
            if key and key in loc_key_index:
                res = resolve_text_const(key, table, ns)
                site["text_resolution"] = res
                site_totals["text_consts_resolved"] += 1
            else:
                lt = site.get("literal_type")
                if site.get("source_string"):
                    site["text_resolution"] = {"kind": "format_or_source_literal", "resolved": False, "literal_type": lt, "source_string": site.get("source_string")}
                elif key:
                    site["text_resolution"] = {"kind": "unresolved_key", "resolved": False, "key": key, "literal_type": lt}
                else:
                    site["text_resolution"] = {"kind": "empty_text_const", "resolved": False, "literal_type": lt}
                site_totals["text_consts_unresolved"] += 1

        # counts for bindings
        for k in ("visibility", "enable", "text_sets", "brush_sets", "style_calls", "property_sets",
                  "timers", "timer_handle_ops", "delays", "delegate_binds", "animation_calls", "text_consts",
                  "object_consts", "soft_object_consts"):
            bindings["counts"][k] = len(bindings[k])

        # Asset refs normalized + checked against asset map.
        asset_refs_out = []
        for r in d.get("asset_refs", []):
            rpkg = normalize_package(r.get("path"))
            is_script = is_script_path(rpkg)
            rec = {
                "name": r.get("name"),
                "class": r.get("class"),
                "path": r.get("path"),
                "package": rpkg,
                "kind": r.get("kind"),
                "referenced_by": r.get("referenced_by", []),
                "is_script_reference": is_script,
                "in_assets_map": (not is_script) and (rpkg in asset_index if rpkg else False),
            }
            asset_refs_out.append(rec)

        packages_out.append({
            "package": pkg,
            "file": p.get("file"),
            "asset_name": p.get("asset_name"),
            "widget_output": "analysis/ui/layouts/" + p.get("widget_output"),
            "class": p.get("class"),
            "parent_class": p.get("parent_class"),
            "class_hierarchy": p.get("class_hierarchy"),
            "root_widget": d.get("root_widget"),
            "root_widget_class": p.get("root_widget_class"),
            "screens": d.get("screens"),
            "hash": _compact_hash_entry(h) if h else None,
            "counts": d.get("counts"),
            "widget_blueprint": {
                "class_export": (d.get("widget_blueprint") or {}).get("class_export"),
                "class_export_index": (d.get("widget_blueprint") or {}).get("class_export_index"),
                "parent_class": (d.get("widget_blueprint") or {}).get("parent_class"),
                "animation_names": (d.get("widget_blueprint") or {}).get("animation_names"),
                "widget_tree_is_empty": (d.get("widget_blueprint") or {}).get("widget_tree_is_empty", False),
                "dynamic_binding_object_count": len((d.get("widget_blueprint") or {}).get("dynamic_binding_objects") or []),
                "defaults": (d.get("widget_blueprint") or {}).get("defaults") or {},
            },
            "widgets": widgets,
            "orphan_widget_paths": d.get("orphan_widget_paths") or [],
            "texts": texts_out,
            "animations": animations_out,
            "bindings": bindings,
            "asset_refs": asset_refs_out,
            "unresolved_refs": d.get("unresolved_refs") or [],
            "issues": d.get("issues") or [],
        })

    packages_out.sort(key=lambda x: x["package"])

    # ---- gaps (evidence-backed) ----
    gaps = []
    empty_tree = [p for p in packages_out if p["counts"]["widgets"] == 0]
    if empty_tree:
        gaps.append({
            "id": "native_rooted_empty_widget_tree",
            "summary": f"{len(empty_tree)} shipped widget Blueprint has an empty cooked WidgetTree (native-rooted).",
            "evidence": {
                "packages": [
                    {
                        "package": p["package"],
                        "asset_name": p["asset_name"],
                        "parent_class": p["parent_class"],
                        "root_widget": p["root_widget"],
                        "widget_tree_is_empty": p["widget_blueprint"]["widget_tree_is_empty"],
                        "defaults": p["widget_blueprint"]["defaults"],
                        "asset_refs": [r["path"] for r in p["asset_refs"]],
                    }
                    for p in empty_tree
                ],
                "detail": "WB_OverkillBonus_C derives from native BCS_OverkillBonusWidget and its WidgetTree export has no root widget; its CDO defaults still reference one Texture2D and Font_Heading.",
            },
            "next_step": "Recover the native BCS_OverkillBonusWidget::RebuildWidget/tick layout from the shipping exe (p44/p55 native UI analysis).",
        })

    root_bindings = animation_counts.get("binding_user_widget_root", 0)
    if root_bindings:
        root_binding_pkgs = []
        for p in packages_out:
            for a in p["animations"]:
                for b in a.get("animation_bindings", []):
                    if (b.get("target") or {}).get("scope") == "user_widget_root":
                        root_binding_pkgs.append({"package": p["package"], "animation": a["name"], "widget_name": b.get("widget_name")})
        gaps.append({
            "id": "animation_bindings_target_user_widget_root",
            "summary": f"{root_bindings} of {animation_counts['animation_bindings']} WidgetAnimation bindings have serialized bIsRootWidget=true; they target the UserWidget instance itself rather than a widget-tree node.",
            "evidence": {"count": root_bindings, "bindings": root_binding_pkgs},
            "next_step": "Apply these tracks to the UserWidget root (RenderOpacity/RenderTransform on the UserWidget) in the GNM/UMG runtime.",
        })

    dyn_anim_calls = animation_counts.get("animation_call_runtime_proxy", 0)
    unresolved_anim_calls = animation_counts.get("animation_call_unresolved", 0)
    if dyn_anim_calls or unresolved_anim_calls:
        proxy_list = []
        for p in packages_out:
            for site in p["bindings"]["animation_calls"]:
                res = site.get("animation_resolution") or {}
                if res.get("scope") in ("runtime_proxy", "unresolved"):
                    proxy_list.append({"package": p["package"], "function": site.get("function"), "call": site.get("call"),
                                       "resolution": res})
        gaps.append({
            "id": "animation_calls_not_statically_linked",
            "summary": f"{dyn_anim_calls} animation call(s) use NewPlayAnimationProxyObject results and {unresolved_anim_calls} use a dynamic expression; they are not statically linked to a named WidgetAnimation.",
            "evidence": {
                "count": dyn_anim_calls + unresolved_anim_calls,
                "resolved_to_named_animation": animation_counts.get("animation_call_animation", 0),
                "samples": proxy_list[:25],
            },
            "next_step": "Recover the proxy creation argument in the control-flow graph (state_probe raw lines / UE decompiler) to bind each proxy call to its animation name.",
        })

    dyn_sites = [m for m in missing_widget_targets if m["category"] in ("visibility", "enable", "text_sets", "brush_sets", "style_calls")]
    if dyn_sites:
        gaps.append({
            "id": "kismet_binding_targets_dynamic_variables",
            "summary": f"{len(dyn_sites)} Kismet Set* binding site(s) call through a local variable or array/call result rather than a named widget instance; target widget is not statically resolvable from bytecode alone.",
            "evidence": {
                "count": len(dyn_sites),
                "by_category": dict(collections.Counter(m["category"] for m in dyn_sites)),
                "sites": dyn_sites[:30],
                "resolved_to_widget_node": sum(v for k, v in target_resolution_counts.items()
                                               if k.split(":", 1)[1] == "widget_node" and k.split(":", 1)[0] in ("visibility", "enable", "text_sets", "brush_sets", "style_calls")),
                "implicit_self_or_root": sum(v for k, v in target_resolution_counts.items()
                                             if k.split(":", 1)[1] == "user_widget_root" and k.split(":", 1)[0] in ("visibility", "enable", "text_sets", "brush_sets", "style_calls")),
            },
            "next_step": "Resolve the dynamic target in the owning function's control-flow/data-flow (e.g. Array_Get over widget arrays) in the native/UMG runtime task.",
        })

    property_sites = []
    for p in packages_out:
        for site in p["bindings"]["property_sets"]:
            res = site.get("target_resolution") or {}
            if res.get("scope") != "widget_node":
                args = site.get("args") or []
                target_arg = args[0] if args else {}
                property_sites.append({
                    "package": p["package"],
                    "asset_name": p["asset_name"],
                    "function": site.get("function"),
                    "line_index": site.get("line_index"),
                    "call": site.get("call"),
                    "target_variable": target_arg.get("name") if isinstance(target_arg, dict) else None,
                    "property_name": args[1].get("value") if len(args) > 1 and isinstance(args[1], dict) else None,
                    "args": args,
                    "target_resolution": res,
                })
    if property_sites:
        gaps.append({
            "id": "kismet_property_sets_on_dynamic_objects",
            "summary": (
                f"{len(property_sites)} Kismet reflection property-set call(s) (SetTextPropertyByName / "
                "SetBoolPropertyByName / SetIntPropertyByName / SetObjectPropertyByName) write properties on "
                "local objects returned by Create/Spawn calls rather than named widget instances; no widget-tree "
                "node is assigned by these sites."
            ),
            "evidence": {
                "count": len(property_sites),
                "by_call": dict(sorted(collections.Counter(x["call"] for x in property_sites).items())),
                "target_variables": sorted({x["target_variable"] for x in property_sites if x["target_variable"]}),
                "sites": property_sites[:25],
                "widget_node_property_sets": sum(
                    1 for p in packages_out for s in p["bindings"]["property_sets"]
                    if (s.get("target_resolution") or {}).get("scope") == "widget_node"
                ),
            },
            "next_step": (
                "Treat these as runtime data-object writes (e.g. WB_GameOver created dialog text fields, "
                "WB_MainGame_DrawCard spawned skill/drink data); resolve the returned object class at the "
                "Create/Spawn call when wiring gameplay data."
            ),
        })

    if site_totals["text_consts_unresolved"]:
        unresolved_tc = []
        for p in packages_out:
            for site in p["bindings"]["text_consts"]:
                res = site.get("text_resolution") or {}
                if not res.get("resolved"):
                    unresolved_tc.append({"package": p["package"], "function": site.get("function"),
                                          "key": site.get("key"), "source_string": site.get("source_string"),
                                          "kind": res.get("kind")})
        gaps.append({
            "id": "kismet_text_constants_not_localized_keys",
            "summary": f"{site_totals['text_consts_unresolved']} of {site_totals['text_consts_resolved'] + site_totals['text_consts_unresolved']} Kismet EX_TextConst sites are not string-table keys (format/source literals or empty constants); only {site_totals['text_consts_resolved']} resolve to localized table entries.",
            "evidence": {
                "resolved": site_totals["text_consts_resolved"],
                "unresolved": site_totals["text_consts_unresolved"],
                "by_kind": dict(collections.Counter(x["kind"] for x in unresolved_tc)),
                "samples": unresolved_tc[:25],
            },
            "next_step": "These are runtime format patterns/source strings; keep as formatting templates and pair with the visible localized key text in the UMG runtime.",
        })

    layout_null_class = [{"package": p["package"], "asset_name": p["asset_name"], "refs": [
        {"path": r["path"], "package": r["package"], "class": r["class"], "kind": r["kind"]} for r in p["asset_refs"] if r["class"] is None]}
        for p in packages_out if any(r["class"] is None for r in p["asset_refs"])]
    if layout_null_class:
        gaps.append({
            "id": "soft_object_refs_without_serialized_class",
            "summary": "Some layout asset refs are soft object properties whose class field is not serialized in the cooked property; target package/class is inferred from the target package type (widget Blueprint / texture inventory) and recorded in widget_assets_map.json.",
            "evidence": {"packages": layout_null_class},
            "next_step": "No action needed for identity (paths resolve to real packages); renderer should resolve class via the target package's asset registry class.",
        })

    # ButtonSlot defaults assumption from e06 layout extraction.
    button_slots = 0
    button_widgets = []
    for p in packages_out:
        for w in p["widgets"]:
            s = w.get("slot") or {}
            if s.get("class") == "ButtonSlot":
                button_slots += 1
                if len(button_widgets) < 25:
                    button_widgets.append({"package": p["package"], "widget": w["path"], "slot": {k: s.get(k) for k in ("padding", "horizontal_alignment", "vertical_alignment")}})
    if button_slots:
        gaps.append({
            "id": "buttonslot_defaults_assumption",
            "summary": f"{button_slots} ButtonSlot records rely on e06 reconstructed UMG defaults (HAlign_Center/VAlign_Center, padding 0) for fields omitted by the cooked package.",
            "evidence": {
                "count": button_slots,
                "assumption": "analysis/ui/layouts/README.md: ButtonSlot omitted fields are filled with UMG button slot default HAlign_Center/VAlign_Center/padding 0; treated as an assumption because native slot defaults are not serialized.",
                "samples": button_widgets[:10],
            },
            "next_step": "Confirm ButtonSlot native defaults against UMG source/shipping exe or observe at runtime if a button layout differs.",
        })

    # localization literal texts note
    if text_totals["literal_base"] or text_totals["literal_culture_invariant"] or text_totals["empty_default"]:
        gaps.append({
            "id": "literal_ftext_not_string_table",
            "summary": f"Of {sum(text_totals.values())} layout FText occurrences, {text_totals['localized_key']} are localized string-table keys (all resolved), {text_totals['literal_base']} are cooked Base literals (GUID history key, no string table), {text_totals['literal_culture_invariant']} are CultureInvariant literals, and {text_totals['empty_default']} are empty default FTexts.",
            "evidence": {
                "counts": dict(text_totals),
                "unresolved_localized_keys": unresolved_loc,
                "languages": languages,
            },
            "next_step": "Keep Base/CultureInvariant literals exactly as cooked; they are source text, not missing localizations.",
        })

    if pause_name_hits == []:
        gaps.append({
            "id": "pause_screen_aliases_game_menu",
            "summary": "No shipped package is named 'pause'; the pause/menu screen is the game_menu group led by WB_GameMenu (BCS_GameMenuWidget).",
            "evidence": {
                "game_menu_packages": screen_by_id.get("game_menu", {}).get("all_packages", []),
                "wb_gamemenu_packages": pause_evidence_packages,
            },
            "next_step": "Route the pause input action to the WB_GameMenu flow; do not invent a separate pause widget.",
        })

    # Unresolved layout refs / missing asset map entries (script enum/class refs are not packages).
    missing_asset_refs = [{"package": p["package"], "ref": r["path"]} for p in packages_out
                          for r in p["asset_refs"] if not r["is_script_reference"] and not r["in_assets_map"]]
    if missing_asset_refs:
        gaps.append({
            "id": "asset_refs_missing_from_asset_map",
            "summary": f"{len(missing_asset_refs)} layout asset ref(s) did not resolve into widget_assets_map.json.",
            "evidence": {"items": missing_asset_refs[:30]},
            "next_step": "Re-run ui_asset_hash_probe with the missing packages and rebuild.",
        })
    ev_missing = [p["package"] for p in packages_out if p["package"] not in evidence_by_package]
    if ev_missing:
        gaps.append({
            "id": "blueprint_evidence_missing_packages",
            "summary": f"{len(ev_missing)} widget package(s) have no Kismet evidence entry.",
            "evidence": {"packages": ev_missing},
            "next_step": "Re-run state_probe over all 101 widget packages and summarize-kismet.",
        })

    # Count localization keys.
    loc_entry_count = len(used_localization)
    total_functions = sum(len(p["bindings"]["functions"]) for p in packages_out)
    total_kismet_lines = sum(p["bindings"]["evidence_counts"]["kismet_lines"] for p in packages_out)
    total_animations = animation_counts.get("animations", 0)
    total_asset_ref_occurrences = sum(len(p["asset_refs"]) for p in packages_out)
    script_ref_occurrences = sum(1 for p in packages_out for r in p["asset_refs"] if r["is_script_reference"])
    script_ref_packages = sorted({r["package"] for p in packages_out for r in p["asset_refs"] if r["is_script_reference"] and r["package"]})
    asset_ref_occurrences = total_asset_ref_occurrences - script_ref_occurrences
    unique_asset_refs = len({r["package"] for p in packages_out for r in p["asset_refs"]
                             if r["package"] and not r["is_script_reference"]})

    doc = {
        "schema": TREES_SCHEMA,
        "tool": TOOL,
        "version": VERSION,
        "method": (
            "Joins committed e06 cooked layout extraction (analysis/ui/layouts, CUE4Parse 1.2.2.202612 from the shipping exe usmap), "
            "p53 Kismet bytecode evidence (tools/gameplay/state_probe -> build_recovered_ui.py summarize-kismet), "
            "p53 package payload hashes (tools/ue5/ui_asset_hash_probe -> analysis/ui/ui_asset_hashes.json), "
            "and x04 localization tables (data/localization/localization.json + analysis/text/localization_map.json). "
            "No original package bytes or media are embedded; only derived metadata and hashes."
        ),
        "generated_from": generated_from,
        "summary": {
            "packages": len(packages_out),
            "screens": len(screens),
            "required_screens": len(required_screens),
            "required_screens_covered": sum(1 for r in required_screens if r["status"] == "covered"),
            "widgets": total_widgets,
            "widget_slots": total_slots,
            "slot_classes": dict(sorted(slot_class_counts.items())),
            "texts": sum(text_totals.values()),
            "texts_by_resolution": dict(sorted(text_totals.items())),
            "localized_keys_used": loc_entry_count,
            "languages": languages,
            "animations": total_animations,
            "animation_packages": sum(1 for p in packages_out if p["animations"]),
            "animation_bindings": animation_counts.get("animation_bindings", 0),
            "animation_binding_target_scopes": {
                k[len("binding_"):]: v for k, v in sorted(animation_counts.items()) if k.startswith("binding_")
            },
            "animation_tracks": animation_counts.get("tracks", 0),
            "animation_keyframes": animation_counts.get("keyframes", 0),
            "animation_call_resolution": {
                k[len("animation_call_"):]: v for k, v in sorted(animation_counts.items()) if k.startswith("animation_call_")
            },
            "asset_refs_occurrences": total_asset_ref_occurrences,
            "asset_refs_package_occurrences": asset_ref_occurrences,
            "asset_refs_unique_packages": unique_asset_refs,
            "asset_refs_script_occurrences": script_ref_occurrences,
            "asset_refs_script_packages": script_ref_packages,
            "kismet_functions": total_functions,
            "kismet_lines": total_kismet_lines,
            "kismet_sites": {k: v for k, v in sorted(site_totals.items())},
            "kismet_target_resolution": dict(sorted(target_resolution_counts.items())),
            "packages_hashed": sum(1 for p in packages_out if p["hash"]),
            "packages_with_issues": sum(1 for p in packages_out if p["issues"] or p["unresolved_refs"]),
            "gaps": len(gaps),
        },
        "screens": screens,
        "required_screens": required_screens,
        "localization": {
            "source": "data/localization/localization.json + analysis/text/localization_map.json",
            "default_language": default_language,
            "languages": languages,
            "entry_count": len(used_localization),
            "entries": dict(sorted(used_localization.items())),
        },
        "packages": packages_out,
        "gaps": gaps,
    }
    return doc


def _input_specs():
    return [
        "analysis/ui/layouts/index.json",
        "analysis/ui/widget_inventory.json",
        "analysis/ui/blueprint_evidence.json",
        "analysis/ui/ui_asset_hashes.json",
        "analysis/text/localization_map.json",
        "data/localization/localization.json",
        "analysis/textures/texture_inventory.json",
        "analysis/textures/texture_fragment.json",
        "data/ui/font_manifest.json",
        "analysis/fonts/font_atlas_manifest.json",
        "analysis/audio/audio_inventory.json",
        "data/audio/audio_catalog.json",
        "analysis/video/video_inventory.json",
        "analysis/video/video_fragment.json",
    ]


def cmd_build(args) -> int:
    root = Path(args.repo_root).resolve()
    out_trees = Path(args.out_trees) if args.out_trees else root / TREES_REL
    out_assets = Path(args.out_assets) if args.out_assets else root / ASSETS_REL

    layout_index = load_json(root / "analysis/ui/layouts/index.json")
    b06_inv = load_json(root / "analysis/ui/widget_inventory.json")
    evidence = load_json(root / "analysis/ui/blueprint_evidence.json")
    hashes_doc = load_json(root / "analysis/ui/ui_asset_hashes.json")
    loc_map = load_json(root / "analysis/text/localization_map.json")
    loc_data = load_json(root / "data/localization/localization.json")
    texture_inv = load_json(root / "analysis/textures/texture_inventory.json")
    texture_frag = load_json(root / "analysis/textures/texture_fragment.json")
    font_manifest = load_json(root / "data/ui/font_manifest.json")
    font_atlas = load_json(root / "analysis/fonts/font_atlas_manifest.json")
    audio_inv = load_json(root / "analysis/audio/audio_inventory.json")
    audio_catalog = load_json(root / "data/audio/audio_catalog.json")
    video_inv = load_json(root / "analysis/video/video_inventory.json")
    video_frag = load_json(root / "analysis/video/video_fragment.json")

    layout_entries = []
    for p in layout_index["packages"]:
        relp = "analysis/ui/layouts/" + p["widget_output"]
        d = load_json(root / relp)
        layout_entries.append((p, relp, d))

    generated_from = {}
    for relp in _input_specs():
        rec = file_record(root, relp)
        generated_from[Path(relp).stem] = rec
    generated_from["widget_layouts"] = layout_files_digest(root, layout_index)

    assets_doc = build_assets_map(
        root, layout_index, layout_entries, evidence, hashes_doc, loc_map, loc_data,
        texture_inv, texture_frag, font_manifest, font_atlas, audio_inv, audio_catalog,
        video_inv, video_frag, b06_inv,
    )
    trees_doc = build_trees(
        root, layout_index, layout_entries, evidence, hashes_doc, loc_map, loc_data,
        b06_inv, assets_doc, generated_from,
    )

    write_json(out_assets, assets_doc)
    write_json(out_trees, trees_doc)

    s = trees_doc["summary"]
    print(f"[build] trees: packages={s['packages']} screens={s['screens']} required={s['required_screens_covered']}/{s['required_screens']} "
          f"widgets={s['widgets']} slots={s['widget_slots']} texts={s['texts']} animations={s['animations']} "
          f"asset_refs={s['asset_refs_unique_packages']} kismet_sites={sum(s['kismet_sites'].values())} gaps={s['gaps']} -> {out_trees}")
    a = assets_doc["summary"]
    print(f"[build] assets: total={a['total_assets']} widgets={a['widget_packages']} hashed={a['hashed_packages']} "
          f"roles={json.dumps(a['by_role'], sort_keys=True)} derived={json.dumps(a['derived'], sort_keys=True)} "
          f"unresolved={a['unresolved_count']} gaps={a['gap_count']} -> {out_assets}")
    return 0


def cmd_check(args) -> int:
    root = Path(args.repo_root).resolve()
    trees_path = root / TREES_REL
    assets_path = root / ASSETS_REL
    schema_trees_path = root / TREES_SCHEMA_REL
    schema_assets_path = root / ASSETS_SCHEMA_REL
    problems = []
    info = []

    for p in (trees_path, assets_path, schema_trees_path, schema_assets_path):
        if not p.is_file():
            problems.append(f"missing required file: {rel(p, root)}")
    if problems:
        for x in problems:
            print(f"[check] FAIL {x}")
        return 1

    trees = load_json(trees_path)
    assets = load_json(assets_path)
    schema_trees = load_json(schema_trees_path)
    schema_assets = load_json(schema_assets_path)

    # 1. JSON Schema validation (stdlib subset validator).
    for doc, schema, name in ((trees, schema_trees, "recovered_widget_trees"), (assets, schema_assets, "widget_assets_map")):
        errs = validate_schema(doc, schema)
        if errs:
            problems.extend(f"{name} schema: {e}" for e in errs[:40])
            if len(errs) > 40:
                problems.append(f"{name} schema: ... {len(errs) - 40} more errors")
        else:
            info.append(f"schema OK: {name} ({schema.get('$id')})")

    # 2. generated_from hashes still match current inputs.
    gf = trees.get("generated_from") or {}
    for key, rec in gf.items():
        if key == "widget_layouts":
            problems.extend(verify_layout_files_digest(root, rec))
            continue
        relp = rec.get("path")
        if not relp:
            problems.append(f"generated_from.{key}: missing path")
            continue
        fp = root / relp
        if not fp.is_file():
            problems.append(f"generated_from.{key}: missing input {relp}")
            continue
        if fp.stat().st_size != rec.get("bytes") or sha256_file(fp) != rec.get("sha256"):
            problems.append(f"generated_from.{key}: input changed since build: {relp}")
    if assets.get("summary", {}).get("gap_count") != len(assets.get("gaps") or []):
        problems.append("assets summary.gap_count != len(gaps)")
    if trees.get("summary", {}).get("gaps") != len(trees.get("gaps") or []):
        problems.append("trees summary.gaps != len(gaps)")

    # 3. layout index / package coverage.
    layout_index = load_json(root / "analysis/ui/layouts/index.json")
    layout_pkgs = [p["package"] for p in layout_index["packages"]]
    trees_pkgs = {p["package"]: p for p in trees.get("packages", [])}
    if set(layout_pkgs) != set(trees_pkgs):
        problems.append(f"trees packages ({len(trees_pkgs)}) != layout index packages ({len(layout_pkgs)})")
    if trees["summary"]["packages"] != len(trees["packages"]):
        problems.append("trees summary.packages mismatch")

    # 4. hash manifest consistency.
    hashes = {a["package"]: a for a in load_json(root / "analysis/ui/ui_asset_hashes.json").get("assets", [])}
    for pkg, p in trees_pkgs.items():
        h = p.get("hash")
        if not h or not h.get("sha256"):
            problems.append(f"trees package missing hash: {pkg}")
        elif pkg in hashes and (h["sha256"] != hashes[pkg]["sha256"] or h["size"] != hashes[pkg]["size"]):
            problems.append(f"trees hash mismatch for {pkg}")
        elif pkg not in hashes:
            problems.append(f"trees hash package not in ui_asset_hashes: {pkg}")
        # counts + widget structure
        c = p.get("counts") or {}
        if len(p.get("widgets", [])) != c.get("widgets"):
            problems.append(f"widget count mismatch in {pkg}")
        slots = sum(1 for w in p.get("widgets", []) if w.get("slot"))
        if slots != c.get("widget_slots"):
            problems.append(f"slot count mismatch in {pkg}")
        paths = {w["path"] for w in p.get("widgets", [])}
        for w in p.get("widgets", []):
            if w.get("parent") is not None:
                if w["parent"] not in paths:
                    problems.append(f"{pkg}: widget parent missing for {w['path']}")
                if not w.get("slot"):
                    problems.append(f"{pkg}: non-root widget without slot: {w['path']}")
            if not w.get("reachable_from_root"):
                problems.append(f"{pkg}: unreachable widget {w['path']}")
        if len(p.get("texts", [])) != c.get("texts"):
            problems.append(f"texts count mismatch in {pkg}")
        if len(p.get("animations", [])) != c.get("animations"):
            problems.append(f"animations count mismatch in {pkg}")
        if len(p.get("asset_refs", [])) != c.get("asset_refs"):
            problems.append(f"asset_refs count mismatch in {pkg}")
        # animation bindings all resolved
        for a in p.get("animations", []):
            for b in a.get("animation_bindings", []):
                tgt = b.get("target") or {}
                if tgt.get("scope") == "unresolved":
                    problems.append(f"{pkg}: unresolved animation binding target in {a.get('name')}")
                if tgt.get("scope") == "widget_node" and tgt.get("widget_path") not in paths:
                    problems.append(f"{pkg}: animation target widget path missing: {tgt.get('widget_path')}")
        # text localization resolution
        for t in p.get("texts", []):
            res = t.get("resolution") or {}
            if t.get("history_type") == "StringTableEntry":
                if not res.get("resolved"):
                    problems.append(f"{pkg}: unresolved localized text key {t.get('key')}")
                else:
                    ent = (trees.get("localization", {}).get("entries") or {}).get(res.get("entry_key"))
                    if not ent:
                        problems.append(f"{pkg}: localized entry missing in global localization: {res.get('entry_key')}")
                    else:
                        langs = trees.get("localization", {}).get("languages") or []
                        missing_langs = [l for l in langs if l not in (ent.get("values") or {})]
                        if missing_langs:
                            problems.append(f"{pkg}: localization {res.get('entry_key')} missing languages {missing_langs[:3]}")

    # 5. localization values equality with committed runtime table.
    loc_data = load_json(root / "data/localization/localization.json")
    for entry_key, ent in (trees.get("localization", {}).get("entries") or {}).items():
        src = (loc_data.get("entries") or {}).get(entry_key)
        if src is None:
            problems.append(f"localization entry not in committed table: {entry_key}")
            continue
        for lang, val in (ent.get("values") or {}).items():
            if src.get(lang) != val:
                problems.append(f"localization value mismatch {entry_key}[{lang}]")
                break

    # 6. required screens coverage.
    req = {r["required"]: r for r in trees.get("required_screens", [])}
    for name in REQUIRED_SCREENS:
        r = req.get(name)
        if not r:
            problems.append(f"required screen missing: {name}")
        elif r.get("status") != "covered" or not r.get("matched_packages"):
            problems.append(f"required screen not covered: {name}")
        else:
            for pkg in r.get("matched_packages", []):
                if pkg not in trees_pkgs:
                    problems.append(f"required screen {name} references unknown package {pkg}")
    info.append(f"required screens covered: {sum(1 for n in REQUIRED_SCREENS if req.get(n, {}).get('status') == 'covered')}/{len(REQUIRED_SCREENS)}")

    # 7. asset map consistency.
    asset_list = assets.get("assets", [])
    asset_index = {a["package"]: a for a in asset_list}
    if len(asset_index) != len(asset_list):
        problems.append("duplicate package entries in widget_assets_map")
    if assets["summary"]["total_assets"] != len(asset_list):
        problems.append("assets summary.total_assets mismatch")
    if set(asset_index) != set(hashes):
        # asset map must hash every asset it lists; extra hashes not referenced are allowed only if documented.
        extra = sorted(set(hashes) - set(asset_index))
        missing = sorted(set(asset_index) - set(hashes))
        if missing:
            problems.append(f"assets missing from ui_asset_hashes: {missing[:5]}")
        if extra:
            problems.append(f"ui_asset_hashes has {len(extra)} packages not in asset map (expected union of layout+kismet refs): {extra[:5]}")
    for pkg, a in asset_index.items():
        h = a.get("hash")
        if not h or h.get("sha256") != hashes.get(pkg, {}).get("sha256"):
            problems.append(f"asset hash mismatch: {pkg}")
        if not a.get("roles"):
            problems.append(f"asset without role: {pkg}")
    for p in trees.get("packages", []):
        for r in p.get("asset_refs", []):
            rp = r.get("package")
            if r.get("is_script_reference"):
                if r.get("in_assets_map"):
                    problems.append(f"script asset ref incorrectly flagged in map: {p['package']} -> {r.get('path')}")
                if not is_script_path(rp):
                    problems.append(f"script asset ref lacks /Script/ package: {p['package']} -> {r.get('path')}")
                continue
            if not rp or rp not in asset_index:
                problems.append(f"asset ref not in map: {p['package']} -> {r.get('path')}")
            elif not r.get("in_assets_map"):
                problems.append(f"asset ref flag false: {p['package']} -> {r.get('path')}")
    for g_key in ("unresolved",):
        if assets.get(g_key):
            problems.append(f"assets map has unresolved entries: {len(assets[g_key])}")

    # 8. Kismet evidence consistency with blueprint_evidence.json.
    ev = {p["package"]: p for p in load_json(root / "analysis/ui/blueprint_evidence.json").get("packages", [])}
    for pkg, p in trees_pkgs.items():
        e = ev.get(pkg)
        if not e:
            problems.append(f"blueprint evidence missing package: {pkg}")
            continue
        b = p.get("bindings") or {}
        for k in ("visibility", "enable", "text_sets", "brush_sets", "style_calls", "property_sets", "timers",
                  "timer_handle_ops", "delays", "delegate_binds", "animation_calls", "text_consts"):
            if len(b.get(k) or []) != len(e.get(k) or []):
                problems.append(f"{pkg}: bindings.{k} count mismatch")
        if b.get("evidence_counts", {}).get("functions") != len(e.get("functions", [])):
            problems.append(f"{pkg}: function count mismatch")

    # Print result.
    for line in info:
        print(f"[check] {line}")
    if problems:
        for x in problems[:80]:
            print(f"[check] FAIL {x}")
        if len(problems) > 80:
            print(f"[check] FAIL ... {len(problems) - 80} more problems")
        print(f"[check] FAILED ({len(problems)} problem(s))")
        return 1
    print(f"[check] OK trees={rel(trees_path, root)} assets={rel(assets_path, root)} "
          f"trees_sha256={sha256_file(trees_path)} assets_sha256={sha256_file(assets_path)}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("summarize-kismet")
    sp.add_argument("--state-probe", required=True)
    sp.add_argument("--out", required=True)
    sp.add_argument("--source-sha256", default=None)
    sp.set_defaults(func=summarize_kismet)

    # build/check registered later in file
    ap_build = sub.add_parser("build")
    ap_build.add_argument("--repo-root", default=".")
    ap_build.add_argument("--out-trees", default=None)
    ap_build.add_argument("--out-assets", default=None)
    ap_build.set_defaults(func=cmd_build)

    ap_check = sub.add_parser("check")
    ap_check.add_argument("--repo-root", default=".")
    ap_check.set_defaults(func=cmd_check)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
