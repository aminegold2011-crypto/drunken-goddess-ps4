#!/usr/bin/env python3
"""Linearize CUE4Parse K2 ScriptBytecode JSON into readable Blueprint pseudocode.

Input is the derived artifact produced by ``tools/ue5/search_bp_dump --bp-out``
(``dgps4.search_bp_bytecode/2`` or ``/1``) or ``tools/ue5/event_schema_dump --bp-out``.
Only derived bytecode metadata is read; no original game files are required.

Each top-level K2 statement carries its serialized byte ``StatementIndex``
(written by the dumper from ``KismetExpression.StatementIndex``).  Event
wrapper functions call ``ExecuteUbergraph_<BP>(<byte offset>)``; jump offsets,
``EX_PushExecutionFlow.PushingAddress``, ``EX_SkipOffsetConst`` latent-action
resume offsets and ``EX_SwitchValue`` case offsets all use those same byte
offsets, so the printer resolves every target to ``L<statement index>``.

Usage:
  k2_bytecode_printer.py <dump.json> --listing-out <listing.md>
  k2_bytecode_printer.py <dump.json> --summary-out <summary.json>
  optional: --package <substr> (repeatable), --function <substr>
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Iterable


def short_object_name(name: str) -> str:
    if not isinstance(name, str):
        return str(name)
    s = name.strip()
    if "'" in s:
        s = s.split("'", 1)[1]
        if s.endswith("'"):
            s = s[:-1]
    if ":" in s:
        cls, memb = s.split(":", 1)
        cls = cls.rsplit(".", 1)[-1].rsplit("/", 1)[-1]
        return f"{cls}.{memb}"
    return s


def object_ref_parts(val: Any) -> tuple[str, str]:
    """Return (short_name, object_path) for an FPackageIndex serialized dict."""
    if not isinstance(val, dict):
        return (str(val), "")
    oname = val.get("ObjectName") or ""
    opath = val.get("ObjectPath") or ""
    return (short_object_name(oname) if oname else short_object_name(opath), str(opath))


def prop_path(ref: dict) -> str:
    path = ref.get("Path")
    if isinstance(path, list):
        return ".".join(str(p) for p in path)
    return ""


def prop_owner(ref: dict) -> str:
    owner = ref.get("ResolvedOwner")
    if isinstance(owner, dict):
        return short_object_name(owner.get("ObjectName", ""))
    return ""


def prop_ref_desc(ref: Any, include_owner: bool = True) -> str:
    """Describe a K2 variable/field reference."""
    if not isinstance(ref, dict):
        return str(ref)
    path = prop_path(ref)
    if path:
        owner = prop_owner(ref)
        if include_owner and owner:
            return f"{owner}.{path}"
        return path
    prop = ref.get("Property")
    if isinstance(prop, dict):
        name = str(prop.get("Name", "?"))
        return name
    return "?"


def prop_member(ref: Any) -> str:
    if not isinstance(ref, dict):
        return str(ref)
    path = prop_path(ref)
    if path:
        return path
    prop = ref.get("Property")
    if isinstance(prop, dict):
        return str(prop.get("Name", "?"))
    return "?"


def prop_type(ref: Any) -> str:
    if not isinstance(ref, dict):
        return ""
    prop = ref.get("Property")
    if not isinstance(prop, dict):
        return ""
    t = str(prop.get("Type", ""))
    pc = prop.get("PropertyClass")
    if isinstance(pc, dict) and pc.get("ObjectName"):
        t += ":" + short_object_name(pc["ObjectName"])
    return t


class Printer:
    def __init__(self, current_owner: str, offsets: dict[int, int]):
        self.owner = current_owner
        self.offsets = offsets

    def label(self, offset: Any, prefix: str = "") -> str:
        if not isinstance(offset, int):
            return f"{prefix}{offset}"
        idx = self.offsets.get(offset)
        if idx is None:
            return f"{prefix}{offset}?"
        return f"L{idx:04d} (@{offset})"

    def expr(self, node: Any, indent: int = 0) -> str:
        if node is None:
            return "<null>"
        if isinstance(node, list):
            return "[" + ", ".join(self.expr(x, indent) for x in node) + "]"
        if not isinstance(node, dict):
            return json.dumps(node, ensure_ascii=False)
        tok = node.get("Token")
        if tok == "EX_EndFunctionParms":
            return ""
        if tok in ("EX_LocalVariable", "EX_LocalOutVariable"):
            name = prop_ref_desc(node.get("Variable"), include_owner=False)
            return f"&{name}" if tok == "EX_LocalOutVariable" else name
        if tok == "EX_InstanceVariable":
            var = node.get("Variable") or {}
            return prop_ref_desc(var, include_owner=True)
        if tok == "EX_DefaultVariable":
            return f"default.{prop_ref_desc(node.get('Variable'), include_owner=False)}"
        if tok == "EX_Self":
            return "self"
        if tok == "EX_Nothing":
            return "None"
        if tok == "EX_NothingInt32":
            return f"None<{node.get('Value')}>"
        if tok in ("EX_True", "EX_False"):
            return "true" if tok == "EX_True" else "false"
        if tok in ("EX_NoObject", "EX_NoInterface"):
            return "null"
        if tok in ("EX_IntConst", "EX_ByteConst", "EX_IntConstByte", "EX_Int64Const", "EX_UInt64Const"):
            return str(node.get("Value"))
        if tok == "EX_IntZero":
            return "0"
        if tok == "EX_IntOne":
            return "1"
        if tok == "EX_BitFieldConst":
            return f"bitfield({node.get('Value')}, {node.get('Name')})"
        if tok in ("EX_FloatConst", "EX_DoubleConst"):
            return repr(node.get("Value"))
        if tok == "EX_StringConst":
            return json.dumps(node.get("Value"), ensure_ascii=False)
        if tok == "EX_UnicodeStringConst":
            return json.dumps(node.get("Value"), ensure_ascii=False)
        if tok == "EX_NameConst":
            return f"'{node.get('Value')}'"
        if tok == "EX_TextConst":
            val = node.get("Value") or {}
            if isinstance(val, dict):
                table = val.get("TableIdString")
                key = val.get("KeyString")
                tval = lambda x: x.get("Value") if isinstance(x, dict) else (str(x) if x is not None else None)
                if table is not None or key is not None:
                    return f"TEXT(table={tval(table)!r}, key={tval(key)!r})"
                if "SourceString" in val:
                    return f"TEXT({val.get('SourceString')!r})"
                if "Value" in val:
                    return f"TEXT({val.get('Value')!r})"
            return f"TEXT({json.dumps(val, ensure_ascii=False)[:120]})"
        if tok == "EX_ObjectConst":
            short, path = object_ref_parts(node.get("Value"))
            return short
        if tok == "EX_SoftObjectConst":
            val = node.get("Value")
            return "soft:" + self.expr(val, indent)
        if tok in ("EX_VectorConst", "EX_RotationConst", "EX_TransformConst"):
            return f"{tok[3:-5]}({json.dumps(node.get('Value', node), ensure_ascii=False)[:160]})"
        if tok == "EX_SkipOffsetConst":
            v = node.get("Value")
            if isinstance(v, int) and v in self.offsets:
                return f"@skip({v}->L{self.offsets[v]:04d})"
            return f"@skip({v})"
        if tok == "EX_Cast":
            return f"{node.get('ConversionType')}({self.expr(node.get('Target'), indent)})"
        if tok in ("EX_DynamicCast", "EX_MetaCast"):
            cls = object_ref_parts(node.get("InterfaceClass"))[0]
            op = "dynamic_cast" if tok == "EX_DynamicCast" else "meta_cast"
            return f"{op}<{cls}>({self.expr(node.get('Target'), indent)})"
        if tok == "EX_StructMemberContext":
            return f"{self.expr(node.get('StructExpression'), indent)}.{prop_member(node.get('Property'))}"
        if tok == "EX_StructConst":
            st = object_ref_parts(node.get("Struct"))[0]
            if st.endswith("LatentActionInfo"):
                props = node.get("Properties") or []
                if len(props) == 4:
                    return (
                        "LatentActionInfo{"
                        f"skip={self.expr(props[0], indent)}, uuid={self.expr(props[1], indent)}, "
                        f"event={self.expr(props[2], indent)}, target={self.expr(props[3], indent)}"
                        "}"
                    )
            parts = [self.expr(p, indent) for p in (node.get("Properties") or [])]
            return f"{st}{{{', '.join(parts)}}}"
        if tok == "EX_ArrayConst":
            elems = node.get("Elements") or node.get("Values") or []
            inner = object_ref_parts(node.get("InnerProperty"))[0] if node.get("InnerProperty") else ""
            return f"[{', '.join(self.expr(x, indent) for x in elems)}]"
        if tok == "EX_MapConst":
            keys = node.get("Keys") or []
            vals = node.get("Values") or []
            pairs = [f"{self.expr(k, indent)}: {self.expr(v, indent)}" for k, v in zip(keys, vals)]
            return "{" + ", ".join(pairs) + "}"
        if tok == "EX_SetConst":
            elems = node.get("Elements") or node.get("Values") or []
            return "{" + ", ".join(self.expr(x, indent) for x in elems) + "}"
        if tok == "EX_SetArray":
            lhs = self.expr(node.get("AssigningProperty"), indent)
            elems = node.get("Elements") or []
            return f"{lhs} = [{', '.join(self.expr(e, indent) for e in elems)}]"
        if tok == "EX_SetMap":
            lhs = self.expr(node.get("AssigningProperty"), indent)
            return f"{lhs} = {{map}}"
        if tok == "EX_InterfaceContext":
            return self.expr(node.get("InterfaceValue"), indent)
        if tok == "EX_Context":
            return self.context(node, indent)
        if tok == "EX_Context_FailSilent":
            return self.context(node, indent) + "?"
        if tok in ("EX_FinalFunction", "EX_CallMath", "EX_LocalFinalFunction",
                   "EX_VirtualFunction", "EX_LocalVirtualFunction"):
            return self.call(node, indent)
        if tok == "EX_ComputedJump":
            return f"goto *{self.expr(node.get('CodeOffsetExpression'), indent)}"
        if tok == "EX_SwitchValue":
            return self.switch_inline(node, indent)
        if tok == "EX_BindDelegate":
            return (
                f"bind {self.expr(node.get('ObjectTerm'), indent)}.{node.get('FunctionName')}"
                f" -> {self.expr(node.get('Delegate'), indent)}"
            )
        if tok == "EX_AddMulticastDelegate":
            return (
                f"add_delegate({self.expr(node.get('MulticastDelegate'), indent)}, "
                f"{self.expr(node.get('Delegate'), indent)})"
            )
        if tok in ("EX_RemoveMulticastDelegate", "EX_ClearMulticastDelegate", "EX_CallMulticastDelegate"):
            return f"{tok[3:]}({', '.join(self.expr(v, indent) for k, v in node.items() if k != 'Token')})"
        if tok == "EX_ArrayGetByRef":
            return f"{self.expr(node.get('ArrayTerm'), indent)}[{self.expr(node.get('ArrayIndexTerm'), indent)}]"
        if tok == "EX_ArrayLength":
            return f"len({self.expr(node.get('ArrayTerm'), indent)})"
        if tok == "EX_FieldPathConst":
            return f"fieldpath({self.expr(node.get('Value'), indent)})"
        # fallback: show token and compact scalar/child fields
        parts = []
        for k, v in node.items():
            if k in ("Token", "StatementIndex", "ObjectPath"):
                continue
            parts.append(f"{k}={self.expr(v, indent)}")
        return f"{tok}({', '.join(parts)})"

    def call(self, node: dict, indent: int = 0) -> str:
        tok = node.get("Token")
        fn = node.get("Function")
        if isinstance(fn, dict):
            fname = short_object_name(fn.get("ObjectName", "?"))
            if not fname:
                fname = object_ref_parts(fn)[0]
        else:
            fname = str(fn)
        args = []
        for p in node.get("Parameters") or []:
            if isinstance(p, dict) and p.get("Token") == "EX_EndFunctionParms":
                continue
            args.append(self.expr(p, indent))
        if tok in ("EX_VirtualFunction", "EX_LocalVirtualFunction") and isinstance(fn, str):
            fname = fn
        # Annotate ubergraph entry byte offsets when the target map is available.
        if "ExecuteUbergraph_" in fname and len(args) >= 1:
            base = fname.split(".")[-1]
            if base in self.ubergraph_maps and len(args) == 1:
                arg0 = (node.get("Parameters") or [None])[0]
                if isinstance(arg0, dict) and arg0.get("Token") == "EX_IntConst":
                    off = arg0.get("Value")
                    idx = self.ubergraph_maps[base].get(off)
                    if idx is not None:
                        args[0] = f"{off} -> L{idx:04d}"
        return f"{fname}({', '.join(args)})"

    def context(self, node: dict, indent: int = 0) -> str:
        obj = self.expr(node.get("ObjectExpression"), indent)
        ctx = node.get("ContextExpression")
        if not isinstance(ctx, dict):
            return f"{obj}.{self.expr(ctx, indent)}"
        ctok = ctx.get("Token")
        if ctok in ("EX_FinalFunction", "EX_VirtualFunction", "EX_LocalFinalFunction", "EX_LocalVirtualFunction"):
            fn = ctx.get("Function")
            if isinstance(fn, dict):
                fname = short_object_name(fn.get("ObjectName", "?")).split(".")[-1]
            else:
                fname = str(fn)
            args = []
            for p in ctx.get("Parameters") or []:
                if isinstance(p, dict) and p.get("Token") == "EX_EndFunctionParms":
                    continue
                args.append(self.expr(p, indent))
            return f"{obj}.{fname}({', '.join(args)})"
        if ctok == "EX_InstanceVariable":
            var = ctx.get("Variable") or {}
            return f"{obj}.{prop_member(var)}"
        if ctok == "EX_StructMemberContext":
            return f"{obj}.{prop_member(ctx.get('Property'))}"
        if ctok in ("EX_CallMath", "EX_FinalFunction"):
            return f"{obj}.{self.call(ctx, indent)}"
        return f"{obj}.{self.expr(ctx, indent)}"

    def switch_inline(self, node: dict, indent: int) -> str:
        idx = self.expr(node.get("IndexTerm"), indent)
        cases = []
        for c in node.get("Cases") or []:
            v = self.expr(c.get("CaseIndexValueTerm"), indent)
            term = self.expr(c.get("CaseTerm"), indent)
            nxt = c.get("NextOffset")
            cases.append(f"case {v}: {term} [next={self.label(nxt)}]")
        default = self.expr(node.get("DefaultTerm"), indent)
        end = node.get("EndGotoOffset")
        return (
            f"switch({idx}) {{ " + "; ".join(cases)
            + f"; default: {default} }} end={self.label(end)}"
        )

    def stmt(self, node: Any, idx: int) -> list[str]:
        if not isinstance(node, dict):
            return [f"  S{idx:04d} @?: {self.expr(node)}"]
        tok = node.get("Token")
        off = node.get("StatementIndex")
        loc = f"  S{idx:04d} @{off}:"
        if tok in ("EX_Let", "EX_LetObj", "EX_LetBool", "EX_LetWeakObjPtr",
                   "EX_LetMulticastDelegate", "EX_LetDelegate"):
            lhs = self.expr(node.get("Variable"))
            rhs = self.expr(node.get("Expression"))
            return [f"{loc} {lhs} = {rhs}"]
        if tok == "EX_LetValueOnPersistentFrame":
            dest = prop_member(node.get("DestinationProperty"))
            return [f"{loc} self.{dest} = {self.expr(node.get('AssignmentExpression'))}"]
        if tok == "EX_SetArray":
            lhs = self.expr(node.get("AssigningProperty"))
            elems = ", ".join(self.expr(e) for e in (node.get("Elements") or []))
            return [f"{loc} {lhs} = [{elems}]"]
        if tok == "EX_Jump":
            return [f"{loc} goto {self.label(node.get('CodeOffset'))}"]
        if tok == "EX_JumpIfNot":
            return [f"{loc} if (!{self.expr(node.get('BooleanExpression'))}) goto {self.label(node.get('CodeOffset'))}"]
        if tok == "EX_PushExecutionFlow":
            return [f"{loc} push_return {self.label(node.get('PushingAddress'))}"]
        if tok == "EX_PopExecutionFlow":
            return [f"{loc} pop_execution_flow (jump to top of return stack)"]
        if tok == "EX_PopExecutionFlowIfNot":
            return [f"{loc} if (!{self.expr(node.get('BooleanExpression'))}) pop_execution_flow"]
        if tok == "EX_Return":
            e = self.expr(node.get("Expression"))
            if e == "None":
                return [f"{loc} return"]
            return [f"{loc} return {e}"]
        if tok == "EX_EndOfScript":
            return [f"{loc} end_of_script"]
        if tok == "EX_ComputedJump":
            return [f"{loc} goto *{self.expr(node.get('CodeOffsetExpression'))}"]
        if tok == "EX_SwitchValue":
            return [f"{loc} {self.switch_inline(node, 0)}"]
        if tok == "EX_AddMulticastDelegate":
            return [f"{loc} {self.expr(node)}"]
        if tok == "EX_BindDelegate":
            return [f"{loc} {self.expr(node)}"]
        if tok == "EX_Skip":
            return [f"{loc} skip({self.label(node.get('CodeOffset'))})"]
        if tok == "EX_Assert":
            return [f"{loc} assert({self.expr(node.get('AssertExpression'))})"]
        return [f"{loc} {self.expr(node)}"]


def collect_offsets(bytecode: list) -> dict[int, int]:
    return {
        st["StatementIndex"]: i
        for i, st in enumerate(bytecode)
        if isinstance(st, dict) and isinstance(st.get("StatementIndex"), int)
    }


def collect_ubergraph_maps(pkg: dict) -> dict[str, dict[int, int]]:
    out: dict[str, dict[int, int]] = {}
    for e in pkg.get("exports", []):
        if "bytecode" in e and isinstance(e.get("name"), str) and e["name"].startswith("ExecuteUbergraph_"):
            out[e["name"]] = collect_offsets(e.get("bytecode") or [])
    return out


def summarize_function(exp: dict, offsets: dict[int, int]) -> dict:
    tokens: collections.Counter = collections.Counter()
    calls: list[str] = []
    local_virtuals: list[str] = []
    object_consts: list[dict] = []
    float_consts: list[float] = []
    int_consts: list[int] = []
    name_consts: list[str] = []
    string_consts: list[str] = []
    text_consts: list[dict] = []
    local_vars: list[str] = []
    instance_vars: list[dict] = []
    jump_targets: list[int] = []
    unresolved_targets: list[int] = []
    entry_calls: list[dict] = []

    def add_unique(lst, item):
        if item not in lst:
            lst.append(item)

    def walk(node):
        if isinstance(node, dict):
            tok = node.get("Token")
            if isinstance(tok, str):
                tokens[tok] += 1
                if tok in ("EX_FinalFunction", "EX_LocalFinalFunction", "EX_CallMath"):
                    fn = node.get("Function")
                    name = short_object_name(fn.get("ObjectName", "")) if isinstance(fn, dict) else str(fn)
                    if name:
                        add_unique(calls, name)
                        if "ExecuteUbergraph_" in name:
                            base = name.split(".")[-1]
                            params = node.get("Parameters") or []
                            if len(params) == 1 and isinstance(params[0], dict) and params[0].get("Token") == "EX_IntConst":
                                off = params[0].get("Value")
                                entry_calls.append({
                                    "ubergraph": base,
                                    "byte_offset": off,
                                    "target_statement_index": offsets.get(off),
                                })
                elif tok in ("EX_LocalVirtualFunction", "EX_VirtualFunction"):
                    fn = node.get("Function")
                    name = short_object_name(fn.get("ObjectName", "")) if isinstance(fn, dict) else str(fn)
                    if name:
                        add_unique(local_virtuals, name)
                elif tok == "EX_ObjectConst":
                    short, path = object_ref_parts(node.get("Value"))
                    rec = {"name": short, "path": path}
                    add_unique(object_consts, rec)
                elif tok in ("EX_FloatConst", "EX_DoubleConst"):
                    v = node.get("Value")
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        add_unique(float_consts, float(v))
                elif tok in ("EX_IntConst", "EX_ByteConst", "EX_IntConstByte"):
                    v = node.get("Value")
                    if isinstance(v, int) and not isinstance(v, bool):
                        add_unique(int_consts, v)
                elif tok == "EX_NameConst":
                    if isinstance(node.get("Value"), str):
                        add_unique(name_consts, node["Value"])
                elif tok == "EX_StringConst":
                    if isinstance(node.get("Value"), str):
                        add_unique(string_consts, node["Value"])
                elif tok == "EX_TextConst":
                    val = node.get("Value") or {}
                    if isinstance(val, dict):
                        table = val.get("TableIdString")
                        key = val.get("KeyString")
                        rec = {
                            "table": table.get("Value") if isinstance(table, dict) else None,
                            "key": key.get("Value") if isinstance(key, dict) else None,
                            "source": val.get("SourceString") or val.get("Value"),
                        }
                        add_unique(text_consts, rec)
                elif tok == "EX_LocalVariable":
                    var = node.get("Variable")
                    if isinstance(var, dict):
                        add_unique(local_vars, prop_ref_desc(var, include_owner=False))
                elif tok == "EX_InstanceVariable":
                    var = node.get("Variable") or {}
                    if isinstance(var, dict):
                        rec = {
                            "property": prop_ref_desc(var, include_owner=True),
                            "owner": prop_owner(var),
                            "path": prop_path(var),
                        }
                        add_unique(instance_vars, rec)
                elif tok in ("EX_Jump", "EX_JumpIfNot", "EX_PushExecutionFlow"):
                    off = node.get("CodeOffset", node.get("PushingAddress"))
                    if isinstance(off, int):
                        if off not in jump_targets:
                            jump_targets.append(off)
                        if off not in offsets and off not in unresolved_targets:
                            unresolved_targets.append(off)
                elif tok == "EX_SwitchValue":
                    for key in ("EndGotoOffset",):
                        off = node.get(key)
                        if isinstance(off, int):
                            add_unique(jump_targets, off)
                            if off not in offsets:
                                add_unique(unresolved_targets, off)
                    for c in node.get("Cases") or []:
                        if isinstance(c, dict):
                            off = c.get("NextOffset")
                            if isinstance(off, int):
                                add_unique(jump_targets, off)
                                if off not in offsets:
                                    add_unique(unresolved_targets, off)
            for k, v in node.items():
                if k in ("ObjectPath",):
                    continue
                walk(v)
        elif isinstance(node, list):
            for x in node:
                walk(x)

    bytecode = exp.get("bytecode") or []

    def collect_edges(stmt_index: int, node: Any) -> list[dict]:
        """Per-statement control-flow offsets (jumps, pushes, latent skips, switches)."""
        edges: list[dict] = []

        def add_edge(kind: str, off: Any):
            if isinstance(off, int):
                edges.append({
                    "kind": kind,
                    "kind_offset": off,
                    "target_statement_index": offsets.get(off),
                })

        def edge_walk(cur: Any):
            if isinstance(cur, dict):
                tok = cur.get("Token")
                if tok in ("EX_Jump", "EX_JumpIfNot"):
                    add_edge(tok, cur.get("CodeOffset"))
                elif tok == "EX_PushExecutionFlow":
                    add_edge(tok, cur.get("PushingAddress"))
                elif tok == "EX_Skip":
                    add_edge(tok, cur.get("CodeOffset"))
                elif tok == "EX_SkipOffsetConst":
                    add_edge(tok, cur.get("Value"))
                elif tok == "EX_SwitchValue":
                    add_edge("EX_SwitchValue.EndGotoOffset", cur.get("EndGotoOffset"))
                    for c in cur.get("Cases") or []:
                        if isinstance(c, dict):
                            add_edge("EX_SwitchValue.CaseNextOffset", c.get("NextOffset"))
                for k, v in cur.items():
                    if k != "ObjectPath":
                        edge_walk(v)
            elif isinstance(cur, list):
                for x in cur:
                    edge_walk(x)

        edge_walk(node)
        if not edges:
            return []
        return [{
            "statement_index": stmt_index,
            "statement_offset": node.get("StatementIndex") if isinstance(node, dict) else None,
            "edges": edges,
        }]

    statement_edges: list[dict] = []
    for si, st in enumerate(bytecode):
        if isinstance(st, dict):
            statement_edges.extend(collect_edges(si, st))
    walk(bytecode)
    return {
        "name": exp.get("name"),
        "bytecode_count": exp.get("bytecode_count"),
        "function_fields": {
            "flags": (exp.get("function_fields") or {}).get("UFunction.FunctionFlags"),
            "event_graph_function": (exp.get("function_fields") or {}).get("UFunction.EventGraphFunction"),
            "event_graph_call_offset": (exp.get("function_fields") or {}).get("UFunction.EventGraphCallOffset"),
            "children": (exp.get("function_fields") or {}).get("UStruct.ChildProperties"),
        },
        "tokens": {k: int(tokens[k]) for k in sorted(tokens)},
        "calls": sorted(set(calls)),
        "virtual_calls": sorted(set(local_virtuals)),
        "entry_calls": entry_calls,
        "statement_edges": statement_edges,
        "object_constants": sorted(object_consts, key=lambda r: (r["name"], r["path"])),
        "float_constants": sorted(set(float_consts)),
        "int_constants": sorted(set(int_consts)),
        "name_constants": sorted(set(name_consts)),
        "string_constants": sorted(set(string_consts)),
        "text_constants": text_consts,
        "local_variables": local_vars,
        "instance_variables": instance_vars,
        "jump_targets": sorted(set(jump_targets)),
        "jump_target_statements": {
            str(off): offsets.get(off) for off in sorted(set(jump_targets))
        },
        "unresolved_targets": sorted(set(unresolved_targets)),
    }


def print_package(pkg: dict, out_lines: list[str], function_filter: str | None) -> int:
    path = pkg.get("file", "?")
    out_lines.append(f"## Package `{path}`")
    out_lines.append("")
    exports = pkg.get("exports", [])
    out_lines.append(
        "Exports: "
        + ", ".join(f"{e.get('index')}:{e.get('name')}[{e.get('type')}]" for e in exports[:90])
    )
    out_lines.append("")
    ubergraph_maps = collect_ubergraph_maps(pkg)
    printed = 0
    for e in exports:
        if "bytecode" not in e:
            continue
        name = e.get("name", "")
        if function_filter and function_filter.lower() not in name.lower():
            continue
        bc = e.get("bytecode") or []
        offsets = collect_offsets(bc)
        printer = Printer(name, offsets)
        printer.ubergraph_maps = ubergraph_maps
        flags = (e.get("function_fields") or {}).get("UFunction.FunctionFlags", "")
        out_lines.append(
            f"### Function `{name}` (statements: {e.get('bytecode_count')}, class={e.get('class')}, flags={flags})"
        )
        if ubergraph_maps and name.startswith("ExecuteUbergraph_"):
            # Show which event wrappers enter which statements.
            entries = []
            for other in exports:
                for st in other.get("bytecode") or []:
                    def find_calls(node):
                        if isinstance(node, dict):
                            if node.get("Token") in ("EX_FinalFunction", "EX_LocalFinalFunction", "EX_CallMath"):
                                fn = node.get("Function")
                                fname = short_object_name(fn.get("ObjectName", "")) if isinstance(fn, dict) else str(fn)
                                if fname.endswith("." + name) or fname == name:
                                    params = node.get("Parameters") or []
                                    if len(params) == 1 and isinstance(params[0], dict) and params[0].get("Token") == "EX_IntConst":
                                        off = params[0].get("Value")
                                        entries.append(f"{other.get('name')} -> L{offsets.get(off, '?'):04d} (@{off})")
                            for v in node.values():
                                find_calls(v)
                        elif isinstance(node, list):
                            for x in node:
                                find_calls(x)
                    find_calls(st)
            if entries:
                out_lines.append("Event entry points: " + "; ".join(entries))
        out_lines.append("```text")
        for i, st in enumerate(bc):
            for line in printer.stmt(st, i):
                out_lines.append(line)
        out_lines.append("```")
        out_lines.append("")
        printed += 1
    return printed


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dump", help="path to search_bp_bytecode JSON")
    ap.add_argument("--package", action="append", default=[], help="substring filter on package file path")
    ap.add_argument("--function", default=None, help="substring filter on function name")
    ap.add_argument("--listing-out", default=None, help="write linearized markdown listing")
    ap.add_argument("--summary-out", default=None, help="write compact per-function summary JSON")
    args = ap.parse_args(argv)

    dump_path = Path(args.dump)
    dump_sha256 = hashlib.sha256(dump_path.read_bytes()).hexdigest()
    doc = json.loads(dump_path.read_text(encoding="utf-8"))
    packages = doc.get("packages", [])
    if args.package:
        packages = [p for p in packages if any(s.lower() in p.get("file", "").lower() for s in args.package)]

    if args.listing_out:
        lines: list[str] = [
            "# K2 bytecode linearized listing",
            "",
            f"Source dump schema: `{doc.get('schema')}`; packages: {len(packages)}",
            "",
        ]
        total = 0
        for p in packages:
            total += print_package(p, lines, args.function)
        out = Path(args.listing_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"[k2] listing wrote {out} ({total} functions)")

    if args.summary_out:
        summary_packages = []
        for p in packages:
            funcs = []
            ubergraph_maps = collect_ubergraph_maps(p)
            for e in p.get("exports", []):
                if "bytecode" not in e:
                    continue
                if args.function and args.function.lower() not in e.get("name", "").lower():
                    continue
                bc = e.get("bytecode") or []
                offsets = collect_offsets(bc)
                s = summarize_function(e, offsets)
                s["class"] = e.get("class")
                s["statement_offsets"] = [
                    {"index": i, "offset": st.get("StatementIndex"), "token": st.get("Token")}
                    for i, st in enumerate(bc) if isinstance(st, dict)
                ]
                # resolve wrapper entry calls against the ubergraph they invoke
                for ec in s.get("entry_calls", []):
                    target_map = ubergraph_maps.get(ec["ubergraph"])
                    if target_map is not None:
                        ec["target_statement_index"] = target_map.get(ec["byte_offset"])
                funcs.append(s)
            classes = []
            defaults = []
            for e in p.get("exports", []):
                sf = e.get("struct_fields")
                if isinstance(sf, dict):
                    sup = sf.get("UStruct.SuperStruct") or {}
                    cdo = sf.get("UClass.ClassDefaultObject") or {}
                    classes.append({
                        "index": e.get("index"),
                        "name": e.get("name"),
                        "super_name": sup.get("name") if isinstance(sup, dict) else None,
                        "super_path": sup.get("path") if isinstance(sup, dict) else None,
                        "super_class": sup.get("class") if isinstance(sup, dict) else None,
                        "cdo_name": cdo.get("name") if isinstance(cdo, dict) else None,
                    })
                if isinstance(e.get("name"), str) and e["name"].startswith("Default__"):
                    defaults.append({
                        "index": e.get("index"),
                        "name": e.get("name"),
                        "class": e.get("class"),
                        "properties": e.get("properties") or [],
                    })
            summary_packages.append({
                "file": p.get("file"),
                "classes": classes,
                "defaults": defaults,
                "exports": [
                    {
                        "index": e.get("index"),
                        "name": e.get("name"),
                        "type": e.get("type"),
                        "class": e.get("class"),
                        "outer_index": e.get("outer_index"),
                    }
                    for e in p.get("exports", [])
                ],
                "functions": funcs,
            })
        summary = {
            "schema": "dgps4.search_bp_bytecode_summary/2",
            "source_schema": doc.get("schema"),
            "source_dump_sha256": dump_sha256,
            "source_tool": doc.get("tool"),
            "source_egame": doc.get("egame"),
            "source_usmap_sha256": doc.get("usmap_sha256"),
            "cue4parse_version": doc.get("cue4parse_version"),
            "filters": doc.get("filters"),
            "source_package_count": doc.get("package_count"),
            "source_function_count": doc.get("function_count"),
            "source_bytecode_expression_count": doc.get("bytecode_expression_count"),
            "source_error_count": doc.get("error_count"),
            "source_errors": doc.get("errors"),
            "package_count": len(summary_packages),
            "function_count": sum(len(p["functions"]) for p in summary_packages),
            "packages": summary_packages,
        }
        out = Path(args.summary_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[k2] summary wrote {out} ({summary['function_count']} functions)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
